import React, { useState, useEffect, useRef } from 'react';
import { Card, Form, Input, InputNumber, Select, Button, Row, Col, message, Alert, DatePicker, Tooltip, Divider } from 'antd';
import { 
  SafetyCertificateOutlined, 
  PlayCircleOutlined,
  SaveOutlined,
  ReloadOutlined
} from '@ant-design/icons';
import dayjs from 'dayjs';
import ContractInfo from '../../components/ContractInfo';
import { useBacktest } from '../../context/BacktestContext';
import DataProviderSelect from '../../components/DataProviderSelect';
import { applyContractBacktest, normalizeContractMonths, buildBacktestTargets } from '../../utils/contractBacktest';
import { DEFAULT_INITIAL_CASH } from '../../utils/tradingDefaults';
import { strategyParameterKeys, pickStrategyParameters, configuredStrategyValues, buildStrategyParameters, OPTIMIZABLE_STRATEGIES } from '../../utils/backtestStrategies';

import StrategyConfigFields from './StrategyConfigFields';
import BacktestContractFields from './BacktestContractFields';
import BacktestResultPanel from './BacktestResultPanel';
import { useBacktestContracts } from './useBacktestContracts';
import { useSymbolCatalog } from './useSymbolCatalog';

const { Option } = Select;

const BacktestPage = () => {
  const { results, symbols, setSymbols, savedFormValues, setSavedFormValues, savedStrategyType, setSavedStrategyType, selectedStrategies, setSelectedStrategies, strategyConfigs, setStrategyConfigs,
    loading, activeRun, runError, startBacktest, saveBacktestResults, autoOptimize, setAutoOptimize, currentParams, setCurrentParams,
    only159Contracts } = useBacktest();
  const [form] = Form.useForm();
  const [saving, setSaving] = useState(false);
  const pageRef = useRef(null);
  const configRef = useRef(null);
  const resultsRef = useRef(null);
  useEffect(() => {
    if (!loading) return;
    pageRef.current?.parentElement?.scrollTo({ top: 0, behavior: 'instant' });
    configRef.current?.scrollTo({ top: 0, behavior: 'instant' });
    resultsRef.current?.scrollTo({ top: 0, behavior: 'instant' });
  }, [loading]);
  const [defaultDateRange] = useState(() => [
    dayjs('2025-01-01'),
    dayjs(new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Shanghai' })),
  ]);
  const [strategyType, setStrategyType] = useState(savedStrategyType || 'MA20MA55CrossoverStrategy');
  const [isFullScreen, setIsFullScreen] = useState(false);

  const contracts = useBacktestContracts(form);
  const { market: selectedMarket, provider: selectedProvider } = contracts;
  const selectedSource = Form.useWatch('data_source', form) || 'main';
  const contractMode = contracts.months.length > 0;
  const { futuresList, stockList, quoteInfo, fetchQuote, switchSymbols, selectSymbol } = useSymbolCatalog({
    form, symbols, setSymbols, savedFormValues, defaultDateRange,
  });

  const onContractChange = selection => {
    const months = contracts.change(selection);
    setSavedFormValues(form.getFieldsValue(true));
    fetchQuote(form.getFieldValue('symbol'), { contract_month: months });
  };

  const onSymbolChange = (value) => {
    contracts.clear();
    selectSymbol(value);
    setSavedFormValues(form.getFieldsValue());
  };

  const activateStrategy = name => {
    const currentValues = form.getFieldsValue(true);
    const configs = { ...strategyConfigs, [strategyType]: pickStrategyParameters(currentValues) };
    setStrategyConfigs(configs);
    setStrategyType(name); setSavedStrategyType(name);
    form.setFieldsValue({ ...Object.fromEntries(strategyParameterKeys.map(key => [key, undefined])),
      ...configuredStrategyValues(name, {}, configs[name]),
      ...(name === 'FusionS1BEStrategy' ? { period: '60' } : {}) });
    setSavedFormValues(form.getFieldsValue(true));
  };

  const onFinish = async (values) => {
    if (loading) return;
    let selectedSymbols = values.symbol;
    // 类型安全检查：确保是数组
    if (selectedSymbols && !Array.isArray(selectedSymbols)) {
        selectedSymbols = [selectedSymbols];
    }

    if (!selectedSymbols || selectedSymbols.length === 0) {
        message.error('请至少选择一个品种');
        return;
    }
    let targets;
    try {
        targets = buildBacktestTargets(selectedSymbols, values.contract_month);
    } catch (error) {
        message.error(error.message);
        return;
    }

    try {
      if (!selectedStrategies.length) throw new Error('请至少选择一个策略');
      if (selectedStrategies.includes('FusionS1BEStrategy') && (values.period !== '60' || values.market_type !== 'futures')) {
          throw new Error('S1-BE 请选择期货60分钟周期');
      }
      const configs = { ...strategyConfigs, [strategyType]: pickStrategyParameters(values) };
      setStrategyConfigs(configs);
      const strategyParameters = selectedStrategies.map(name => {
          const strategyValues = configuredStrategyValues(name, values, configs[name]);
          return {name, params:buildStrategyParameters(name, strategyValues)};
      });
      const tasks = targets.flatMap(target => strategyParameters.map(({name, params}) => {
              const symbolObj = symbols.find(item => item.code === target.base_symbol);
              let payload = {
                  symbol: target.base_symbol, period: values.period, market_type: values.market_type || 'futures',
                  data_source: values.data_source || 'main', synthesize_60: values.synthesize_60 || false,
                  data_provider: values.data_provider || (values.market_type === 'stock' ? 'akshare' : 'tqsdk'),
                  strategy_name: name, strategy_params: { ...params, contract_multiplier: symbolObj?.multiplier || values.contract_multiplier || 1 },
                  initial_cash: Number(values.initial_cash || DEFAULT_INITIAL_CASH), auto_optimize: OPTIMIZABLE_STRATEGIES.has(name) && autoOptimize,
              };
              if (target.contract_month) {
                  const endDate = values.contract_end_dates?.[target.contract_month];
                  payload = applyContractBacktest({ ...payload, contract_end_date: endDate?.format('YYYY-MM-DD') }, target.contract_month);
              } else if (values.date_range?.length === 2) {
                  payload.start_date = values.date_range[0]?.format('YYYY-MM-DD');
                  payload.end_date = values.date_range[1]?.format('YYYY-MM-DD');
              }
              return { payload, symbolName: symbolObj?.name };
      }));
      setCurrentParams(tasks[0].payload.strategy_params);
      setSavedFormValues({ ...values });
      await startBacktest({ tasks, strategy: selectedStrategies.length > 1 ? '多策略回测' : strategyType, period: values.period,
        provider: tasks[0].payload.data_provider,
        unit: selectedStrategies.length > 1 ? '组合' : normalizeContractMonths(values.contract_month).length ? '合约' : '品种' });

    } catch (error) {
      console.error(error);
      message.error('执行出错: ' + error.message);
    }
  };

  const handleSaveBacktest = async () => {
    if (!results) return;
    setSaving(true);
    try {
      const count = await saveBacktestResults(results, {
        symbol: form.getFieldValue('symbol'), period: form.getFieldValue('period'),
        strategy_name: strategyType, strategy_params: currentParams || {},
      });
      if (!count) message.warning('暂无成功的回测结果可保存');
      else message.success(count > 1 ? `已保存 ${count} 项回测结果` : '回测结果已保存');
    } catch (error) {
      message.error('保存未全部完成，重试会跳过已保存项目：' + error.message);
    } finally { setSaving(false); }
  };

  return (
    <div ref={pageRef} className="backtest-page" style={{ height: '100%', minHeight: 0, boxSizing: 'border-box', padding: '20px 24px', overflow: 'hidden' }}>
        <Row gutter={20} style={{ height: '100%', minHeight: 0 }}>
            <Col span={isFullScreen ? 0 : 6} style={{ height: '100%', minHeight: 0, minWidth: 0, display: isFullScreen ? 'none' : 'block' }}>
            <Card ref={configRef} className="analysis-card" title={<span style={{ fontWeight: 700 }}><SafetyCertificateOutlined style={{ color: 'var(--brand)', marginRight: 6 }} />策略配置</span>} variant="borderless" style={{ height: '100%', overflowY: 'auto' }}>
                <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: '1px', color: 'var(--text-muted)', marginBottom: 12 }}>01 · 标的与行情</div>
                <Form form={form} layout="vertical" onFinish={onFinish} 
                    onValuesChange={(changedValues, allValues) => {
                        setSavedFormValues(allValues);
                        setStrategyConfigs(previous => ({...previous,[strategyType]:pickStrategyParameters(allValues)}));
                    }}
                    initialValues={{
                    market_type: 'futures',
                    initial_cash: DEFAULT_INITIAL_CASH,
                    period: '60',
                    date_range: defaultDateRange,
                    entry_delay_bars: 0,
                    exit_delay_bars: 0,
                    fast_period: 20,
                    slow_period: 55,
                    atr_period: 14,
                    atr_multiplier: 2.0,
                    risk_per_trade: 0.02,
                    contract_multiplier: 30,
                    ma_period: 55,
                    macd_fast: 12,
                    macd_slow: 26,
                    macd_signal: 9
                }}>
                <Form.Item name="market_type" label="市场类型">
                    <Select onChange={(val) => {
                        contracts.clear();
                        form.setFieldsValue({ symbol: undefined });
                        if (val === 'stock') {
                            form.setFieldsValue({ data_source: 'main', data_provider: 'akshare' });
                        } else {
                            form.setFieldsValue({ data_provider: 'tqsdk' });
                        }
                        switchSymbols(val, val === 'stock' ? stockList : futuresList);
                        setSavedFormValues(form.getFieldsValue());
                    }}>
                    <Option value="futures">期货</Option>
                    <Option value="stock">股票</Option>
                    </Select>
                </Form.Item>

                <DataProviderSelect form={form} contractOnly={contractMode} onChange={(value) => fetchQuote(form.getFieldValue('symbol'), { data_provider: value })} />

                <Form.Item 
                    name="data_source" 
                    label="合约口径"
                    initialValue="main"
                    tooltip="选择'主力连续'将使用主力合约拼接数据；选择'加权指数'将使用加权指数数据(如可用)"
                    shouldUpdate={(prev, curr) => prev.market_type !== curr.market_type}
                >
                    <Select disabled={selectedMarket === 'stock' || contractMode} onChange={(value) => fetchQuote(form.getFieldValue('symbol'), { data_source: value })}>
                    <Option value="main">{contractMode ? '具体合约' : '主力连续'}</Option>
                    <Option value="weighted" disabled={selectedProvider === 'akshare'}>{selectedProvider === 'tqsdk' ? '加权指数（天勤）' : '加权指数'}</Option>
                    </Select>
                </Form.Item>

                {selectedMarket === 'futures' && selectedProvider === 'akshare' && selectedSource === 'weighted' && !contractMode &&
                    <Alert type="warning" showIcon message="新浪未提供可确认的加权指数；请选择主力连续，或切换天勤 / 掘金。" />}
                {selectedMarket === 'futures' && selectedProvider === 'tqsdk' && selectedSource === 'weighted' && !contractMode &&
                    <Alert type="info" showIcon style={{ marginBottom: 16 }}
                        message="天勤加权指数回测"
                        description="采用各在市合约昨持仓量加权的品种指数。该指数不可直接交易，收益为按指数价格模拟的结果；选择具体合约会切换为该合约行情。" />}


                <Form.Item name="initial_cash" label="初始资金">
                    <Input type="number" step="10000" />
                </Form.Item>

                <Form.Item noStyle shouldUpdate={(prev, curr) => prev.market_type !== curr.market_type}>
                    {() => {
                        return (
                            <Form.Item name="symbol" label={`交易品种 (共${symbols.length}个)`} rules={[{ required: true }]}>
                                    <Select 
                                    onChange={onSymbolChange}
                                    showSearch
                                    mode="multiple"
                                    maxTagCount="responsive"
                                    placeholder="选择或搜索品种 (支持多选)"
                                    filterOption={(input, option) => {
                                        const children = option.children ? option.children.toString().toLowerCase() : '';
                                        const value = option.value ? option.value.toString().toLowerCase() : '';
                                        const inputLower = input.toLowerCase();
                                        return children.includes(inputLower) || value.includes(inputLower);
                                    }}
                                    >
                                    {symbols.map(s => (
                                        <Option key={s.code} value={s.code}>{s.name}</Option>
                                    ))}
                                    </Select>
                            </Form.Item>
                        );
                    }}
                </Form.Item>

                <BacktestContractFields contracts={contracts} disabled={loading}
                    only159Contracts={only159Contracts} onChange={onContractChange} />

                <ContractInfo 
                    form={form} 
                    quoteInfo={quoteInfo} 
                />

                <Divider style={{ margin: '14px 0' }} />
                <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: '1px', color: 'var(--text-muted)', marginBottom: 12 }}>02 · 策略与执行</div>

                <StrategyConfigFields
                    strategyType={strategyType}
                    selectedStrategies={selectedStrategies}
                    setSelectedStrategies={setSelectedStrategies}
                    activateStrategy={activateStrategy}
                    loading={loading}
                    autoOptimize={autoOptimize}
                    setAutoOptimize={setAutoOptimize}
                >
                    <Form.Item label="回测周期" name="period">
                        <Select>
                        <Option value="daily">日线</Option>
                        <Option value="weekly">周线</Option>
                        <Option value="60">60分钟</Option>
                        <Option value="30">30分钟</Option>
                        <Option value="15">15分钟</Option>
                        <Option value="5">5分钟</Option>
                        </Select>
                    </Form.Item>

                    <Form.Item label="时间范围" name="date_range" hidden={contractMode}>
                        <DatePicker.RangePicker style={{ width: '100%' }} />
                    </Form.Item>

                    <Row gutter={12}>
                        {[['entry_delay_bars', '开仓 K 线'], ['exit_delay_bars', '平仓 K 线']].map(([name, label]) => (
                            <Col span={12} key={name}>
                                <Form.Item name={name} label={label} tooltip="0 为不额外延迟，在下一根开盘成交；1 也沿用下一根开盘，2 = 第二根。" rules={[
                                    { required: true, message: '请输入 K 线根数' },
                                    { validator: (_, value) => value == null || (Number.isInteger(value) && value >= 0) ? Promise.resolve() : Promise.reject(new Error('须为大于等于 0 的整数')) },
                                ]}>
                                    <InputNumber min={0} precision={0} style={{ width: '100%' }} />
                                </Form.Item>
                            </Col>
                        ))}
                    </Row>
                    <div style={{ color: 'var(--text-muted)', fontSize: 12, lineHeight: 1.7, marginTop: -8, marginBottom: 20 }}>
                        默认 0 = 不额外延迟，下一根开盘成交；1 沿用下一根开盘，2 = 第二根开盘。适用于信号市价单；反手取两者较大值，止盈止损挂单保持触价成交。
                    </div>
                </StrategyConfigFields>

                <Form.Item style={{ marginBottom: 10 }}>
                    <Button 
                    type="primary" 
                    htmlType="submit" 
                    loading={loading} 
                    block 
                    size="large"
                    icon={<PlayCircleOutlined />}
                    style={{ 
                        height: '44px', 
                        fontSize: '15px', 
                        fontWeight: 600, 
                        borderRadius: '10px', 
                    }}
                    >
                    开始回测
                    </Button>
                </Form.Item>
                <Row gutter={10}>
                    <Col span={12}>
                        <Tooltip title="保存当前回测配置和结果">
                        <Button icon={<SaveOutlined />} onClick={handleSaveBacktest} loading={saving} block disabled={!results}>
                            保存结果
                        </Button>
                        </Tooltip>
                    </Col>
                    <Col span={12}>
                        <Tooltip title="重新运行回测以刷新图表">
                        <Button icon={<ReloadOutlined />} onClick={form.submit} disabled={loading} block>
                            刷新图表
                        </Button>
                        </Tooltip>
                    </Col>
                </Row>
                </Form>
            </Card>
            </Col>
            
            <Col ref={resultsRef} role="region" aria-label="策略回测结果" tabIndex={0} span={isFullScreen ? 24 : 18} style={{ height: '100%', minHeight: 0, minWidth: 0, overflow: 'auto' }}>
                <BacktestResultPanel
                    results={results}
                    symbols={symbols}
                    loading={loading}
                    activeRun={activeRun}
                    runError={runError}
                    isFullScreen={isFullScreen}
                    onToggleFullScreen={() => setIsFullScreen(!isFullScreen)}
                />
            </Col>
        </Row>
    </div>
  );
};

export default BacktestPage;
