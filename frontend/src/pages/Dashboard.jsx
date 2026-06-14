import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import * as api from '../api';

export default function Dashboard() {
  const navigate = useNavigate();
  const [groups, setGroups] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');
  const [creating, setCreating] = useState(false);

  const fetchGroups = async () => {
    try {
      const res = await api.listGroups();
      setGroups(res.data.results || res.data);
    } catch {
      setGroups([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchGroups();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError('');
    setCreating(true);
    try {
      await api.createGroup({ name, description });
      setName('');
      setDescription('');
      setShowForm(false);
      fetchGroups();
    } catch (err) {
      const msg = err.response?.data;
      setError(typeof msg === 'object' ? Object.values(msg).flat().join(' ') : msg || 'Failed');
    } finally {
      setCreating(false);
    }
  };

  if (loading) return <div className="page-container"><p className="loading">Loading…</p></div>;

  return (
    <div className="page-container">
      <div className="page-header">
        <h1>Your Groups</h1>
        <button className="btn btn-primary" onClick={() => setShowForm(!showForm)}>
          {showForm ? 'Cancel' : '+ Create Group'}
        </button>
      </div>

      {showForm && (
        <div className="card form-card">
          <h3>New Group</h3>
          {error && <div className="alert alert-error">{error}</div>}
          <form onSubmit={handleCreate}>
            <div className="form-group">
              <label htmlFor="group-name">Group Name</label>
              <input
                id="group-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                autoFocus
              />
            </div>
            <div className="form-group">
              <label htmlFor="group-desc">Description (optional)</label>
              <input
                id="group-desc"
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={creating}>
              {creating ? 'Creating…' : 'Create'}
            </button>
          </form>
        </div>
      )}

      {groups.length === 0 ? (
        <div className="empty-state">
          <p>No groups yet. Create one to get started!</p>
        </div>
      ) : (
        <div className="card-grid">
          {groups.map((g) => (
            <div key={g.id} className="card group-card" onClick={() => navigate(`/groups/${g.id}`)}>
              <h3>{g.name}</h3>
              {g.description && <p className="text-muted">{g.description}</p>}
              <div className="group-meta">
                <span className="badge">{g.members?.length ?? '–'} members</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
