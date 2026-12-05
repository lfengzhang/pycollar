import React, { lazy, Suspense } from 'react';
import { Alert, Skeleton } from 'antd';
import BacktestLoading from '../../components/BacktestLoading';
import BacktestEmptyState from './BacktestEmptyState';

const SingleBacktestResult = lazy(() => import('./SingleBacktestResult'));
const BatchBacktestResult = lazy(() => import('./BatchBacktestResult'));

const BacktestResultPanel = ({ results, symbols, loading, activeRun, runError,
  isFullScreen, onToggleFullScreen }) => {
  if (loading && activeRun) return <BacktestLoading run={activeRun} />;
  if (runError) return <Alert type="error" showIcon message="回测失败" description={runError} />;
  if (!results) return <BacktestEmptyState />;
  return (
    <Suspense fallback={<Skeleton active />}>
      {results.isBatch ? (
        <BatchBacktestResult
          results={results}
          symbols={symbols}
          isFullScreen={isFullScreen}
          onToggleFullScreen={onToggleFullScreen}
        />
      ) : (
        <SingleBacktestResult results={results} />
      )}
    </Suspense>
  );
};

export default BacktestResultPanel;
