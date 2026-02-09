import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { ScenarioProvider } from './context/ScenarioContext';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import SignalPanel from './pages/SignalPanel';
import DecisionDetail from './pages/DecisionDetail';
import CorrelationView from './pages/CorrelationView';

function App() {
  return (
    <BrowserRouter>
      <ScenarioProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/signals" element={<SignalPanel />} />
            <Route path="/decision" element={<DecisionDetail />} />
            <Route path="/correlations" element={<CorrelationView />} />
          </Route>
        </Routes>
      </ScenarioProvider>
    </BrowserRouter>
  );
}

export default App;
