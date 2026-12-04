import React, { useState } from 'react';
import { X, Calendar, AlertCircle } from 'lucide-react';
import { api } from '../../api';

export default function CrearPeriodoModal({ onClose, onSuccess }) {
  const [nombre, setNombre] = useState('');
  const [fechaInicio, setFechaInicio] = useState('');
  const [fechaFin, setFechaFin] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    if (!nombre.trim()) {
      setError('Ingresa el nombre del periodo académico (ej. 2027-1).');
      return;
    }
    if (!fechaInicio || !fechaFin) {
      setError('Selecciona las fechas de inicio y fin del periodo.');
      return;
    }
    if (fechaFin <= fechaInicio) {
      setError('La fecha de fin debe ser posterior a la fecha de inicio.');
      return;
    }

    setLoading(true);
    try {
      const nuevoPeriodo = await api.crearPeriodo({
        nombre: nombre.trim(),
        fecha_inicio: fechaInicio,
        fecha_fin: fechaFin,
      });
      if (onSuccess) onSuccess(nuevoPeriodo);
      onClose();
    } catch (err) {
      setError(err.message || 'No se pudo crear el periodo académico.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-card" style={{ maxWidth: '460px', width: '92%' }}>
        <div className="modal-header">
          <h3 className="card-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Calendar className="text-primary" size={20} />
            Nuevo Periodo Académico
          </h3>
          <button
            onClick={onClose}
            style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
          >
            <X size={20} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-body" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {error && (
              <div className="alert-banner alert-banner-danger">
                <AlertCircle size={18} style={{ flexShrink: 0 }} />
                <div>{error}</div>
              </div>
            )}

            <div className="form-group">
              <label className="form-label" style={{ fontWeight: 600 }}>
                Nombre del Periodo:
              </label>
              <input
                type="text"
                className="form-control"
                placeholder="Ej. 2027-1, 2027-2, 2027-V"
                value={nombre}
                onChange={(e) => setNombre(e.target.value)}
                required
              />
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                Usa -1 para ciclos impares (I, III, V, VII, IX) y -2 para ciclos pares (II, IV, VI, VIII, X).
              </span>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem' }}>
              <div className="form-group">
                <label className="form-label" style={{ fontWeight: 600 }}>
                  Fecha de Inicio:
                </label>
                <input
                  type="date"
                  className="form-control"
                  value={fechaInicio}
                  onChange={(e) => setFechaInicio(e.target.value)}
                  required
                />
              </div>

              <div className="form-group">
                <label className="form-label" style={{ fontWeight: 600 }}>
                  Fecha de Fin:
                </label>
                <input
                  type="date"
                  className="form-control"
                  value={fechaFin}
                  onChange={(e) => setFechaFin(e.target.value)}
                  required
                />
              </div>
            </div>
          </div>

          <div className="modal-footer" style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
            <button type="button" className="btn btn-outline" onClick={onClose} disabled={loading}>
              Cancelar
            </button>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? 'Guardando...' : 'Crear Periodo'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
