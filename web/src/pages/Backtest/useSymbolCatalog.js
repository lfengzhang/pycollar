import { useCallback, useEffect, useRef, useState } from 'react';
import { message } from 'antd';
import axios from '../../utils/api.js';
import { applyContractBacktest, normalizeContractMonths } from '../../utils/contractBacktest';
import { defaultTradingSymbol } from '../../utils/tradingDefaults';
import { restoreBacktestContracts } from './useBacktestContracts';

// Owns the symbol catalogs, quote lookup and the form draft restoration that runs on mount.
export function useSymbolCatalog({ form, symbols, setSymbols, savedFormValues, defaultDateRange }) {
  const [futuresList, setFuturesList] = useState([]);
  const [stockList, setStockList] = useState([]);
  const [quoteInfo, setQuoteInfo] = useState(null);
  const quoteController = useRef(null);
  const initialDraft = useRef(savedFormValues);

  const cancelQuote = useCallback(() => quoteController.current?.abort(), []);
  const fetchQuote = useCallback((symbol, overrides = {}) => {
    cancelQuote();
    setQuoteInfo(null);
    let targetSymbol = Array.isArray(symbol) ? (symbol.length === 1 ? symbol[0] : null) : symbol;
    if (!targetSymbol) return;
    const marketType = form.getFieldValue('market_type') || 'futures';
    let dataSource = overrides.data_source || form.getFieldValue('data_source') || 'main';
    let dataProvider = overrides.data_provider || form.getFieldValue('data_provider') || (marketType === 'stock' ? 'akshare' : 'tqsdk');
    const months = normalizeContractMonths(Object.hasOwn(overrides, 'contract_month') ? overrides.contract_month : form.getFieldValue('contract_month'));
    if (months.length > 1) return;
    if (months.length === 1 && marketType === 'futures') {
      const specific = applyContractBacktest({ symbol: targetSymbol, market_type: marketType, data_provider: dataProvider }, months[0]);
      targetSymbol = specific.symbol;
      dataSource = specific.data_source;
      dataProvider = specific.data_provider;
    }
    const controller = new AbortController();
    quoteController.current = controller;
    axios.get('/api/quote/latest', { signal: controller.signal,
      params: { symbol: targetSymbol, market_type: marketType, data_source: dataSource, data_provider: dataProvider } })
      .then(res => {
        if (!controller.signal.aborted) setQuoteInfo(res.data);
      })
      .catch(err => {
        if (!controller.signal.aborted) console.error('Failed to fetch quote', err);
      });
  }, [cancelQuote, form]);

  const switchSymbols = useCallback((marketType, list) => {
    setSymbols(list || []);
    if (list && list.length > 0) {
      const defaultSymbol = defaultTradingSymbol(list, marketType);
      form.setFieldsValue({
        symbol: [defaultSymbol.code],
        contract_multiplier: defaultSymbol.multiplier
      });
      fetchQuote(defaultSymbol.code);
    } else {
      form.setFieldsValue({ symbol: [] });
      fetchQuote(null);
    }
  }, [fetchQuote, form, setSymbols]);

  useEffect(() => {
    let active = true;
    // Restore the submitted form immediately, even while catalog requests are pending.
    const draft = initialDraft.current;
    if (draft) {
      const marketType = draft.market_type || 'futures';
      const initialValues = { ...draft,
        date_range: draft.date_range === undefined ? defaultDateRange : draft.date_range,
        entry_delay_bars: draft.entry_delay_bars ?? 0,
        exit_delay_bars: draft.exit_delay_bars ?? 0,
        data_provider: draft.data_provider || (marketType === 'stock' ? 'akshare' : 'tqsdk') };
      if (initialValues.symbol && !Array.isArray(initialValues.symbol)) initialValues.symbol = [initialValues.symbol];
      Object.assign(initialValues, restoreBacktestContracts(initialValues, marketType, defaultDateRange));
      form.setFieldsValue(initialValues);
    } else {
      form.setFieldsValue({ market_type: 'futures', period: '60' });
    }
    const fetchData = async () => {
      try {
        const [futuresRes, stockRes] = await Promise.all([
          axios.get('/api/symbols?market_type=futures'),
          axios.get('/api/symbols?market_type=stock')
        ]);

        const fList = futuresRes.data.futures || [];
        const sList = stockRes.data.stocks || [];
        if (!active) return;

        setFuturesList(fList);
        setStockList(sList);

        const currentValues = form.getFieldsValue(true);
        const marketType = currentValues.market_type || 'futures';
        if (draft || currentValues.symbol?.length) {
          const list = marketType === 'stock' ? sList : fList;
          setSymbols(list || []);
          // 强制刷新 multiplier (防止保存的旧值有误)
          if (currentValues.symbol && currentValues.symbol.length === 1) {
            const targetSymbol = list.find(s => s.code === currentValues.symbol[0]);
            if (targetSymbol) {
              form.setFieldsValue({ contract_multiplier: targetSymbol.multiplier });
            }
          }
          fetchQuote(currentValues.symbol);
        } else {
          // Initialize with futures
          switchSymbols(marketType, marketType === 'stock' ? sList : fList);
        }
      } catch (err) {
        if (!active) return;
        console.error(err);
        message.error('无法连接到后端服务获取品种数据');
      }
    };
    fetchData();

    return () => { active = false; cancelQuote(); };
  }, [cancelQuote, defaultDateRange, fetchQuote, form, setSymbols, switchSymbols]);

  const selectSymbol = useCallback((value) => {
    // value 是数组
    if (Array.isArray(value) && value.length > 0) {
      // 取最后一个选中的作为参考来设置乘数
      const lastSelected = value[value.length - 1];
      const selected = symbols.find(s => s.code === lastSelected);
      if (selected) form.setFieldsValue({ contract_multiplier: selected.multiplier });
      // 如果只选了一个，获取行情；否则清空行情面板以免混淆
      fetchQuote(value.length === 1 ? lastSelected : null);
    } else {
      fetchQuote(null);
    }
  }, [fetchQuote, form, symbols]);

  return { futuresList, stockList, quoteInfo, fetchQuote, switchSymbols, selectSymbol };
}
