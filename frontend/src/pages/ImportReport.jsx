import { useState, useEffect, useCallback } from 'react';
import { useParams, Link } from 'react-router-dom';
import * as api from '../api';

const SEVERITY_COLORS = {
  info: 'badge-info',
  low: 'badge-success',
  medium: 'badge-warning',
  high: 'badge-error',
  critical: 'badge-error',
};

const TYPE_COLORS = {
  duplicate: 'badge-warning',
  missing_field: 'badge-error',
  invalid_amount: 'badge-error',
  currency_mismatch: 'badge-warning',
  date_format: 'badge-warning',
  user_not_found: 'badge-error',
  auto_corrected: 'badge-info',
};

export default function ImportReport() {
  const { id } = useParams();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [anomalyInputs, setAnomalyInputs] = useState({});

  const fetchReport = useCallback(async () => {
    try {
      const res = await api.getImportReport(id);
      setReport(res.data);
    } catch (err) {
      setError('Failed to load import report');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchReport();
  }, [fetchReport]);

  const handleInputChange = (anomalyId, value) => {
    setAnomalyInputs((prev) => ({ ...prev, [anomalyId]: value }));
  };

  const handleApprove = async (anomalyId, approved) => {
    try {
      const data = { approved };
      if (anomalyInputs[anomalyId] !== undefined) {
        data.corrected_value = anomalyInputs[anomalyId];
      }
      await api.approveAnomaly(anomalyId, data);
      fetchReport();
    } catch (err) {
      console.error('Failed to approve anomaly', err);
    }
  };

  if (loading) return <div className="page-container"><p className="loading">Loading report…</p></div>;
  if (error) return <div className="page-container"><div className="alert alert-error">{error}</div></div>;
  if (!report) return <div className="page-container"><p>Report not found.</p></div>;

  const anomalies = report.anomalies || [];
  const totalRows = report.total_rows ?? report.total ?? 0;
  const successful = report.successful_rows ?? report.successful ?? 0;

  return (
    <div className="page-container">
      <h1>Import Report</h1>
      {report.group && (
        <Link to={`/groups/${report.group}`} className="back-link">← Back to Group</Link>
      )}

      <div className="report-summary">
        <div className="card stat-card">
          <span className="stat-value">{totalRows}</span>
          <span className="stat-label">Total Rows</span>
        </div>
        <div className="card stat-card stat-success">
          <span className="stat-value">{successful}</span>
          <span className="stat-label">Successful</span>
        </div>
        <div className="card stat-card stat-warning">
          <span className="stat-value">{anomalies.length}</span>
          <span className="stat-label">Anomalies</span>
        </div>
      </div>

      <h2 style={{ marginTop: '2rem' }}>Anomalies</h2>
      {anomalies.length === 0 ? (
        <div className="card"><p className="text-muted" style={{ padding: '1rem' }}>No anomalies detected. All rows imported successfully!</p></div>
      ) : (
        <div className="anomaly-list">
          {anomalies.map((a) => (
            <div key={a.id} className="card anomaly-card">
              <div className="anomaly-header">
                <div className="anomaly-badges">
                  <span className="badge badge-muted">Row {a.row_number}</span>
                  <span className={`badge ${TYPE_COLORS[a.anomaly_type] || 'badge-muted'}`}>
                    {a.anomaly_type}
                  </span>
                  <span className={`badge ${SEVERITY_COLORS[a.severity] || 'badge-muted'}`}>
                    {a.severity}
                  </span>
                </div>
              </div>

              <p className="anomaly-description">{a.description}</p>

              {(a.original_value || a.corrected_value) && (
                <div className="anomaly-values">
                  {a.original_value && (
                    <div className="anomaly-value">
                      <span className="label">Original:</span>
                      <code className="value-original">{a.original_value}</code>
                    </div>
                  )}
                  {a.corrected_value && (
                    <div className="anomaly-value">
                      <span className="label">Corrected:</span>
                      <code className="value-corrected">{a.corrected_value}</code>
                    </div>
                  )}
                </div>
              )}

              {a.action_taken && (
                <p className="text-muted" style={{ fontSize: '0.85rem', marginTop: '0.5rem' }}>
                  Action: {a.action_taken}
                </p>
              )}

              {a.requires_approval && !a.approved && a.approved === null && (
                <div className="anomaly-actions">
                  {a.anomaly_type === 'missing_payer' && (
                    <div style={{ marginBottom: '0.5rem' }}>
                      <input 
                        type="text" 
                        placeholder="Enter payer name" 
                        className="form-control" 
                        value={anomalyInputs[a.id] || ''}
                        onChange={(e) => handleInputChange(a.id, e.target.value)}
                        style={{ padding: '0.25rem 0.5rem', borderRadius: '4px', border: '1px solid #ccc', marginRight: '0.5rem' }}
                      />
                    </div>
                  )}
                  <button className="btn btn-sm btn-success" onClick={() => handleApprove(a.id, true)}>
                    Approve
                  </button>
                  <button className="btn btn-sm btn-danger" onClick={() => handleApprove(a.id, false)}>
                    Reject
                  </button>
                </div>
              )}
              {a.approved === true && <span className="badge badge-success">Approved</span>}
              {a.approved === false && <span className="badge badge-error">Rejected</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
