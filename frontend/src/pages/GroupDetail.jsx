import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import * as api from '../api';

/* ────────────────────── helpers ────────────────────── */
const STATUS_COLORS = {
  active: 'badge-success',
  pending: 'badge-warning',
  cancelled: 'badge-error',
  duplicate: 'badge-muted',
};

function currency(amount, cur = 'INR') {
  const n = Number(amount);
  if (cur === 'USD') return `$${n.toFixed(2)}`;
  return `₹${n.toFixed(2)}`;
}

function usernameById(members, id) {
  const m = members.find((x) => x.user === id || x.user?.id === id);
  if (!m) return `User #${id}`;
  return typeof m.user === 'object' ? m.user.username : m.user_name || `User #${id}`;
}

/* ═══════════════════ MAIN COMPONENT ═══════════════════ */
export default function GroupDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [group, setGroup] = useState(null);
  const [members, setMembers] = useState([]);
  const [allUsers, setAllUsers] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [balances, setBalances] = useState(null);
  const [settlements, setSettlements] = useState([]);
  const [suggested, setSuggested] = useState([]);
  const [tab, setTab] = useState('expenses');
  const [loading, setLoading] = useState(true);

  const fetchAll = useCallback(async () => {
    try {
      const [gRes, eRes, sRes] = await Promise.all([
        api.getGroup(id),
        api.listExpenses(id),
        api.listSettlements(id),
      ]);
      const g = gRes.data;
      setGroup(g);
      setMembers(g.members || []);
      setExpenses(eRes.data.results || eRes.data);
      setSettlements(sRes.data.results || sRes.data);
    } catch {
      /* ignore */
    } finally {
      setLoading(false);
    }
  }, [id]);

  const fetchBalances = useCallback(async () => {
    try {
      const [bRes, sgRes] = await Promise.all([
        api.getBalances(id),
        api.getSuggestedSettlements(id),
      ]);
      setBalances(bRes.data);
      setSuggested(sgRes.data.settlements || sgRes.data);
    } catch {
      /* ignore */
    }
  }, [id]);

  const fetchUsers = useCallback(async () => {
    try {
      const res = await api.getUsers();
      setAllUsers(res.data.results || res.data);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  useEffect(() => {
    if (tab === 'balances') fetchBalances();
    if (tab === 'members') fetchUsers();
  }, [tab, fetchBalances, fetchUsers]);

  if (loading) return <div className="page-container"><p className="loading">Loading…</p></div>;
  if (!group) return <div className="page-container"><p>Group not found.</p></div>;

  const tabs = ['expenses', 'balances', 'members', 'settlements', 'import'];

  return (
    <div className="page-container">
      <h1>{group.name}</h1>
      {group.description && <p className="text-muted">{group.description}</p>}

      <div className="tabs">
        {tabs.map((t) => (
          <button
            key={t}
            className={`tab ${tab === t ? 'tab-active' : ''}`}
            onClick={() => setTab(t)}
          >
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      <div className="tab-content">
        {tab === 'expenses' && (
          <ExpensesTab
            groupId={id}
            expenses={expenses}
            members={members}
            onRefresh={fetchAll}
          />
        )}
        {tab === 'balances' && (
          <BalancesTab balances={balances} suggested={suggested} members={members} />
        )}
        {tab === 'members' && (
          <MembersTab
            groupId={id}
            members={members}
            allUsers={allUsers}
            onRefresh={fetchAll}
          />
        )}
        {tab === 'settlements' && (
          <SettlementsTab
            groupId={id}
            settlements={settlements}
            members={members}
            onRefresh={fetchAll}
          />
        )}
        {tab === 'import' && (
          <div className="card">
            <h3>Import Expenses from CSV</h3>
            <p className="text-muted">Upload a CSV file to batch-import expenses into this group.</p>
            <button className="btn btn-primary" onClick={() => navigate(`/groups/${id}/import`)}>
              Go to Import Page
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

/* ═══════════════════ EXPENSES TAB ═══════════════════ */
function ExpensesTab({ groupId, expenses, members, onRefresh }) {
  const [showForm, setShowForm] = useState(false);
  const [desc, setDesc] = useState('');
  const [amount, setAmount] = useState('');
  const [cur, setCur] = useState('INR');
  const [exchangeRate, setExchangeRate] = useState('1.00');
  const [paidBy, setPaidBy] = useState('');
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [splitType, setSplitType] = useState('equal');
  const [participants, setParticipants] = useState([]);
  const [splitDetails, setSplitDetails] = useState({});
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const activeMembers = members.filter((m) => !m.left_at);

  const toggleParticipant = (userId) => {
    setParticipants((prev) =>
      prev.includes(userId) ? prev.filter((x) => x !== userId) : [...prev, userId]
    );
  };

  const handleSplitDetailChange = (userId, value) => {
    setSplitDetails((prev) => ({ ...prev, [userId]: value }));
  };

  const getUserId = (m) => (typeof m.user === 'object' ? m.user.id : m.user);
  const getUserName = (m) => (typeof m.user === 'object' ? m.user.username : m.user_name || `User #${m.user}`);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (participants.length === 0) {
      setError('Select at least one participant');
      return;
    }

    const splits = participants.map((userId) => {
      const base = { user: userId };
      if (splitType === 'equal') return base;
      if (splitType === 'unequal') return { ...base, amount: splitDetails[userId] || 0 };
      if (splitType === 'percentage') return { ...base, percentage: splitDetails[userId] || 0 };
      if (splitType === 'share') return { ...base, share: splitDetails[userId] || 1 };
      return base;
    });

    const payload = {
      description: desc,
      amount,
      currency: cur,
      exchange_rate: cur === 'USD' ? exchangeRate : '1.00',
      paid_by: paidBy,
      date,
      split_type: splitType,
      splits,
    };

    setSubmitting(true);
    try {
      await api.createExpense(groupId, payload);
      setShowForm(false);
      setDesc('');
      setAmount('');
      setCur('INR');
      setExchangeRate('1.00');
      setPaidBy('');
      setSplitType('equal');
      setParticipants([]);
      setSplitDetails({});
      onRefresh();
    } catch (err) {
      const msg = err.response?.data;
      setError(typeof msg === 'object' ? JSON.stringify(msg) : msg || 'Failed to create expense');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="section-header">
        <h2>Expenses</h2>
        <button className="btn btn-primary" onClick={() => setShowForm(!showForm)}>
          {showForm ? 'Cancel' : '+ Add Expense'}
        </button>
      </div>

      {showForm && (
        <div className="card form-card">
          <h3>New Expense</h3>
          {error && <div className="alert alert-error">{error}</div>}
          <form onSubmit={handleSubmit}>
            <div className="form-row">
              <div className="form-group flex-1">
                <label>Description</label>
                <input type="text" value={desc} onChange={(e) => setDesc(e.target.value)} required />
              </div>
              <div className="form-group">
                <label>Amount</label>
                <input type="number" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} required />
              </div>
            </div>

            <div className="form-row">
              <div className="form-group">
                <label>Currency</label>
                <select value={cur} onChange={(e) => setCur(e.target.value)}>
                  <option value="INR">INR (₹)</option>
                  <option value="USD">USD ($)</option>
                </select>
              </div>
              {cur === 'USD' && (
                <div className="form-group">
                  <label>Exchange Rate (1 USD = ? INR)</label>
                  <input type="number" step="0.01" value={exchangeRate} onChange={(e) => setExchangeRate(e.target.value)} />
                </div>
              )}
              <div className="form-group">
                <label>Paid By</label>
                <select value={paidBy} onChange={(e) => setPaidBy(e.target.value)} required>
                  <option value="">Select…</option>
                  {activeMembers.map((m) => (
                    <option key={getUserId(m)} value={getUserId(m)}>{getUserName(m)}</option>
                  ))}
                </select>
              </div>
              <div className="form-group">
                <label>Date</label>
                <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
              </div>
            </div>

            <div className="form-group">
              <label>Split Type</label>
              <select value={splitType} onChange={(e) => setSplitType(e.target.value)}>
                <option value="equal">Equal</option>
                <option value="unequal">Unequal (exact amounts)</option>
                <option value="percentage">Percentage</option>
                <option value="share">Share-based</option>
              </select>
            </div>

            <div className="form-group">
              <label>Participants</label>
              <div className="checkbox-grid">
                {activeMembers.map((m) => {
                  const uid = getUserId(m);
                  return (
                    <label key={uid} className="checkbox-label">
                      <input
                        type="checkbox"
                        checked={participants.includes(uid)}
                        onChange={() => toggleParticipant(uid)}
                      />
                      {getUserName(m)}
                      {splitType !== 'equal' && participants.includes(uid) && (
                        <input
                          type="number"
                          step="0.01"
                          className="split-input"
                          placeholder={splitType === 'percentage' ? '%' : splitType === 'share' ? 'shares' : '₹'}
                          value={splitDetails[uid] || ''}
                          onChange={(e) => handleSplitDetailChange(uid, e.target.value)}
                        />
                      )}
                    </label>
                  );
                })}
              </div>
            </div>

            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Adding…' : 'Add Expense'}
            </button>
          </form>
        </div>
      )}

      {expenses.length === 0 ? (
        <div className="empty-state"><p>No expenses yet.</p></div>
      ) : (
        <div className="expense-list">
          {expenses.map((exp) => (
            <div key={exp.id} className="card expense-card">
              <div className="expense-header">
                <div>
                  <h4>{exp.description}</h4>
                  <span className="text-muted">{exp.date}</span>
                </div>
                <div className="expense-right">
                  <span className="expense-amount">{currency(exp.amount, exp.currency)}</span>
                  <span className={`badge ${STATUS_COLORS[exp.status] || 'badge-muted'}`}>
                    {exp.status}
                  </span>
                </div>
              </div>
              <div className="expense-meta">
                <span>Paid by: <strong>{usernameById(members, exp.paid_by)}</strong></span>
                <span>Split: <strong>{exp.split_type}</strong></span>
                {exp.currency === 'USD' && (
                  <span>Rate: <strong>{exp.exchange_rate}</strong></span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/* ═══════════════════ BALANCES TAB ═══════════════════ */
function BalancesTab({ balances, suggested, members }) {
  const [expanded, setExpanded] = useState(null);

  if (!balances) return <p className="loading">Loading balances…</p>;

  const balanceList = balances.balances || balances;
  const items = Array.isArray(balanceList) ? balanceList : Object.entries(balanceList).map(([k, v]) => ({
    user: k,
    ...v,
  }));

  return (
    <div>
      <h2>Balances</h2>
      <div className="card">
        <table className="table">
          <thead>
            <tr>
              <th>Member</th>
              <th>Net Balance</th>
            </tr>
          </thead>
          <tbody>
            {items.map((b, i) => {
              const net = Number(b.net_balance ?? b.net ?? b.amount ?? 0);
              const name = b.user_name || b.username || usernameById(members, b.user || b.user_id);
              const key = b.user || b.user_id || i;
              return (
                <tr
                  key={key}
                  className="clickable-row"
                  onClick={() => setExpanded(expanded === key ? null : key)}
                >
                  <td>{name}</td>
                  <td className={net >= 0 ? 'text-success' : 'text-error'}>
                    {net >= 0 ? '+' : ''}₹{net.toFixed(2)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {expanded !== null && (() => {
          const item = items.find((b) => (b.user || b.user_id) === expanded);
          const breakdown = item?.breakdown || item?.details || [];
          if (breakdown.length === 0) return <p className="text-muted" style={{ padding: '1rem' }}>No itemized breakdown available.</p>;
          return (
            <div className="breakdown-panel">
              <h4>Itemized Breakdown</h4>
              <ul>
                {breakdown.map((d, i) => (
                  <li key={i}>
                    {d.description || d.expense_description || 'Expense'}: <strong>₹{Number(d.amount).toFixed(2)}</strong>
                  </li>
                ))}
              </ul>
            </div>
          );
        })()}
      </div>

      <h3 style={{ marginTop: '2rem' }}>Suggested Settlements</h3>
      {Array.isArray(suggested) && suggested.length > 0 ? (
        <div className="settlement-suggestions">
          {suggested.map((s, i) => (
            <div key={i} className="card suggestion-card">
              <span className="suggestion-arrow">
                <strong>{s.from_name || s.from_user || `User #${s.from}`}</strong>
                &nbsp;pays&nbsp;
                <strong>{s.to_name || s.to_user || `User #${s.to}`}</strong>
              </span>
              <span className="expense-amount">₹{Number(s.amount).toFixed(2)}</span>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-muted">All settled up!</p>
      )}
    </div>
  );
}

/* ═══════════════════ MEMBERS TAB ═══════════════════ */
function MembersTab({ groupId, members, allUsers, onRefresh }) {
  const [newUser, setNewUser] = useState('');
  const [joinDate, setJoinDate] = useState(new Date().toISOString().slice(0, 10));
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const getUserId = (m) => (typeof m.user === 'object' ? m.user.id : m.user);
  const getUserName = (m) => (typeof m.user === 'object' ? m.user.username : m.user_name || `User #${m.user}`);

  const memberUserIds = members.map(getUserId);
  const availableUsers = allUsers.filter((u) => !memberUserIds.includes(u.id));

  const handleAdd = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await api.addMember(groupId, { user: Number(newUser), joined_at: joinDate });
      setNewUser('');
      onRefresh();
    } catch (err) {
      const msg = err.response?.data;
      setError(typeof msg === 'object' ? Object.values(msg).flat().join(' ') : msg || 'Failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRemove = async (userId) => {
    try {
      await api.updateMember(groupId, {
        user: userId,
        left_at: new Date().toISOString().slice(0, 10),
      });
      onRefresh();
    } catch {
      /* ignore */
    }
  };

  return (
    <div>
      <h2>Members</h2>

      <div className="card form-card">
        <h3>Add Member</h3>
        {error && <div className="alert alert-error">{error}</div>}
        <form onSubmit={handleAdd} className="form-row">
          <div className="form-group flex-1">
            <label>User</label>
            <select value={newUser} onChange={(e) => setNewUser(e.target.value)} required>
              <option value="">Select user…</option>
              {availableUsers.map((u) => (
                <option key={u.id} value={u.id}>{u.username}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label>Joined Date</label>
            <input type="date" value={joinDate} onChange={(e) => setJoinDate(e.target.value)} />
          </div>
          <div className="form-group" style={{ alignSelf: 'flex-end' }}>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Adding…' : 'Add'}
            </button>
          </div>
        </form>
      </div>

      <div className="member-list">
        {members.map((m) => (
          <div key={getUserId(m)} className="card member-card">
            <div className="member-info">
              <strong>{getUserName(m)}</strong>
              <span className="text-muted">
                Joined: {m.joined_at || '–'}
                {m.left_at && <> · Left: {m.left_at}</>}
              </span>
            </div>
            {!m.left_at && (
              <button className="btn btn-sm btn-danger" onClick={() => handleRemove(getUserId(m))}>
                Remove
              </button>
            )}
            {m.left_at && <span className="badge badge-muted">Left</span>}
          </div>
        ))}
      </div>
    </div>
  );
}

/* ═══════════════════ SETTLEMENTS TAB ═══════════════════ */
function SettlementsTab({ groupId, settlements, members, onRefresh }) {
  const [showForm, setShowForm] = useState(false);
  const [fromUser, setFromUser] = useState('');
  const [toUser, setToUser] = useState('');
  const [amount, setAmount] = useState('');
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const activeMembers = members.filter((m) => !m.left_at);
  const getUserId = (m) => (typeof m.user === 'object' ? m.user.id : m.user);
  const getUserName = (m) => (typeof m.user === 'object' ? m.user.username : m.user_name || `User #${m.user}`);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (fromUser === toUser) {
      setError('Payer and receiver must be different');
      return;
    }
    setSubmitting(true);
    try {
      await api.createSettlement(groupId, {
        paid_by: Number(fromUser),
        paid_to: Number(toUser),
        amount,
        date,
      });
      setShowForm(false);
      setFromUser('');
      setToUser('');
      setAmount('');
      onRefresh();
    } catch (err) {
      const msg = err.response?.data;
      setError(typeof msg === 'object' ? JSON.stringify(msg) : msg || 'Failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="section-header">
        <h2>Settlements</h2>
        <button className="btn btn-primary" onClick={() => setShowForm(!showForm)}>
          {showForm ? 'Cancel' : '+ Record Settlement'}
        </button>
      </div>

      {showForm && (
        <div className="card form-card">
          <h3>Record Settlement</h3>
          {error && <div className="alert alert-error">{error}</div>}
          <form onSubmit={handleSubmit}>
            <div className="form-row">
              <div className="form-group flex-1">
                <label>From (payer)</label>
                <select value={fromUser} onChange={(e) => setFromUser(e.target.value)} required>
                  <option value="">Select…</option>
                  {activeMembers.map((m) => (
                    <option key={getUserId(m)} value={getUserId(m)}>{getUserName(m)}</option>
                  ))}
                </select>
              </div>
              <div className="form-group flex-1">
                <label>To (receiver)</label>
                <select value={toUser} onChange={(e) => setToUser(e.target.value)} required>
                  <option value="">Select…</option>
                  {activeMembers.map((m) => (
                    <option key={getUserId(m)} value={getUserId(m)}>{getUserName(m)}</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="form-row">
              <div className="form-group flex-1">
                <label>Amount (₹)</label>
                <input type="number" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} required />
              </div>
              <div className="form-group">
                <label>Date</label>
                <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
              </div>
            </div>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Recording…' : 'Record Settlement'}
            </button>
          </form>
        </div>
      )}

      {settlements.length === 0 ? (
        <div className="empty-state"><p>No settlements recorded yet.</p></div>
      ) : (
        <div className="settlement-list">
          {settlements.map((s) => (
            <div key={s.id} className="card settlement-card">
              <div className="settlement-info">
                <span>
                  <strong>{usernameById(members, s.paid_by)}</strong>
                  &nbsp;→&nbsp;
                  <strong>{usernameById(members, s.paid_to)}</strong>
                </span>
                <span className="text-muted">{s.date}</span>
              </div>
              <span className="expense-amount">₹{Number(s.amount).toFixed(2)}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
