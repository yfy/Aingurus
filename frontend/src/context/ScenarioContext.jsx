import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { analyzeScenario, explainScenario, getStatus } from '../api/client';

const ScenarioContext = createContext(null);

export function ScenarioProvider({ children }) {
  const [selectedScenario, setSelectedScenario] = useState('scenario_d');
  const [analysisResult, setAnalysisResult] = useState(null);
  const [explanationResult, setExplanationResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [apiStatus, setApiStatus] = useState(null);

  // Check API status once
  useEffect(() => {
    getStatus()
      .then(setApiStatus)
      .catch(() => setApiStatus(null));
  }, []);

  // Load scenario data
  const loadScenarioData = useCallback(async (scenarioName) => {
    setLoading(true);
    setError(null);

    try {
      const [analysis, explanation] = await Promise.all([
        analyzeScenario(scenarioName),
        explainScenario(scenarioName),
      ]);

      setAnalysisResult(analysis);
      setExplanationResult(explanation);
    } catch (err) {
      const message =
        err.response?.data?.detail ||
        err.message ||
        'API connection error. Is the backend running?';
      setError(message);
      setAnalysisResult(null);
      setExplanationResult(null);
    } finally {
      setLoading(false);
    }
  }, []);

  // Load data on mount and when scenario changes
  useEffect(() => {
    loadScenarioData(selectedScenario);
  }, [selectedScenario, loadScenarioData]);

  const selectScenario = useCallback((scenarioName) => {
    setSelectedScenario(scenarioName);
  }, []);

  const refreshAnalysis = useCallback(() => {
    loadScenarioData(selectedScenario);
  }, [selectedScenario, loadScenarioData]);

  const value = {
    selectedScenario,
    analysisResult,
    explanationResult,
    loading,
    error,
    apiStatus,
    selectScenario,
    refreshAnalysis,
  };

  return (
    <ScenarioContext.Provider value={value}>
      {children}
    </ScenarioContext.Provider>
  );
}

export function useScenario() {
  const context = useContext(ScenarioContext);
  if (!context) {
    throw new Error('useScenario must be used within a ScenarioProvider');
  }
  return context;
}

export default ScenarioContext;
