import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import * as api from '../api';

export default function ImportCSV() {
  const { id: groupId } = useParams();
  const navigate = useNavigate();
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setError('');
    setUploading(true);
    try {
      const res = await api.uploadCSV(groupId, file);
      const reportId = res.data.report_id || res.data.id;
      navigate(`/import-report/${reportId}`);
    } catch (err) {
      const msg = err.response?.data;
      setError(typeof msg === 'object' ? JSON.stringify(msg) : msg || 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="page-container">
      <h1>Import Expenses</h1>
      <p className="text-muted">Upload a CSV file to batch-import expenses into this group.</p>

      <div className="card form-card">
        {error && <div className="alert alert-error">{error}</div>}
        <form onSubmit={handleUpload}>
          <div className="form-group">
            <label>CSV File</label>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setFile(e.target.files[0])}
              required
            />
          </div>
          <div className="form-group">
            <p className="text-muted" style={{ fontSize: '0.85rem' }}>
              Expected columns: date, description, amount, currency, paid_by, split_type, participants
            </p>
          </div>
          <button type="submit" className="btn btn-primary" disabled={uploading || !file}>
            {uploading ? 'Uploading…' : 'Upload & Process'}
          </button>
        </form>
      </div>
    </div>
  );
}
