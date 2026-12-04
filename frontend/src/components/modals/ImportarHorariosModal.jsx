import React, { useState } from 'react';
import { X, UploadCloud, FileText, Download, CheckCircle, AlertCircle, AlertTriangle, Layers } from 'lucide-react';
import { api } from '../../api';

export default function ImportarHorariosModal({ periodoId, periodos = [], onClose, onSuccess }) {
  const [selectedPeriodo, setSelectedPeriodo] = useState(periodoId || periodos[0]?.id || '');
  const [file, setFile] = useState(null);
  const [csvText, setCsvText] = useState('');
  const [inputMode, setInputMode] = useState('file'); // 'file' | 'text'
  const [crearAulas, setCrearAulas] = useState(true);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const handleFileChange = (e) => {
    const selected = e.target.files[0];
    if (selected) {
      setFile(selected);
      setError(null);
      setResult(null);
    }
  };

  const handleEjecutar = async (soloValidar = false) => {
    setError(null);
    setResult(null);

    if (inputMode === 'file' && !file) {
      setError('Por favor, selecciona un archivo CSV para importar.');
      return;
    }
    if (inputMode === 'text' && !csvText.trim()) {
      setError('Por favor, ingresa el contenido CSV.');
      return;
    }

    setLoading(true);
    try {
      let payload;
      if (inputMode === 'file') {
        const formData = new FormData();
        formData.append('archivo', file);
        formData.append('periodo_id', selectedPeriodo);
        formData.append('crear_aulas', crearAulas);
        formData.append('solo_validar', soloValidar);
        payload = formData;
      } else {
        payload = {
          periodo_id: selectedPeriodo,
          contenido_csv: csvText,
          crear_aulas: crearAulas,
          solo_validar: soloValidar,
        };
      }

      const res = await api.importarHorariosCSV(payload);
      setResult({ ...res, soloValidar });

      if (res.exito && !soloValidar) {
        if (onSuccess) onSuccess();
      }
    } catch (err) {
      setError(err.message || 'Error al procesar el archivo CSV.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-card" style={{ maxWidth: '680px', width: '90%' }}>
        <div className="modal-header">
          <h3 className="card-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '8px' }}>
            <UploadCloud className="text-primary" size={22} />
            Carga Masiva de Horarios (CSV / Excel)
          </h3>
          <button
            onClick={onClose}
            style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
          >
            <X size={20} />
          </button>
        </div>

        <div className="modal-body" style={{ maxHeight: '75vh', overflowY: 'auto' }}>
          {error && (
            <div className="alert-banner alert-banner-danger" style={{ marginBottom: '1rem' }}>
              <AlertCircle size={18} style={{ flexShrink: 0 }} />
              <div>{error}</div>
            </div>
          )}

          {result && (
            <div
              className={`alert-banner ${
                result.exito
                  ? 'alert-banner-success'
                  : result.bloques_creados > 0
                  ? 'alert-banner-warning'
                  : 'alert-banner-danger'
              }`}
              style={{ marginBottom: '1.25rem', flexDirection: 'column', alignItems: 'flex-start' }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 600 }}>
                {result.exito ? (
                  <>
                    <CheckCircle size={18} />
                    <span>
                      {result.soloValidar
                        ? '¡Validación exitosa! Todos los registros son correctos y listos para importar.'
                        : `¡Importación completada con éxito! Se registraron ${result.bloques_creados} bloques.`}
                    </span>
                  </>
                ) : (
                  <>
                    <AlertTriangle size={18} />
                    <span>
                      {result.soloValidar
                        ? 'Se encontraron observaciones durante la validación.'
                        : `Importación parcial: se crearon ${result.bloques_creados} bloques, con observaciones.`}
                    </span>
                  </>
                )}
              </div>

              <div style={{ marginTop: '6px', fontSize: '0.85rem' }}>
                Total filas analizadas: <strong>{result.total_filas_procesadas}</strong> | Grupos:{' '}
                <strong>{result.grupos_creados}</strong> | Bloques:{' '}
                <strong>{result.bloques_creados}</strong>
              </div>

              {result.errores && result.errores.length > 0 && (
                <div style={{ marginTop: '10px', width: '100%' }}>
                  <div style={{ fontWeight: 600, fontSize: '0.85rem', marginBottom: '4px' }}>
                    Detalle de errores detectados ({result.errores.length}):
                  </div>
                  <ul
                    style={{
                      maxHeight: '130px',
                      overflowY: 'auto',
                      paddingLeft: '1.25rem',
                      margin: 0,
                      fontSize: '0.82rem',
                      background: 'rgba(0,0,0,0.03)',
                      borderRadius: '4px',
                      padding: '8px 12px 8px 24px',
                    }}
                  >
                    {result.errores.map((err, i) => (
                      <li key={i} style={{ marginBottom: '3px' }}>
                        <strong>Fila {err.fila}:</strong> {err.error}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {/* Selector de Periodo */}
          <div className="form-group" style={{ marginBottom: '1rem' }}>
            <label className="form-label" style={{ fontWeight: 600 }}>
              Periodo Académico de Destino:
            </label>
            <select
              className="form-control"
              value={selectedPeriodo}
              onChange={(e) => setSelectedPeriodo(e.target.value)}
            >
              {periodos.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nombre} {p.activo ? '(Activo)' : ''}
                </option>
              ))}
            </select>
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              Los bloques y grupos se asociarán a este periodo.
            </span>
          </div>

          {/* Plantilla Oficial */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '10px 14px',
              backgroundColor: 'var(--bg-light, #f8fafc)',
              border: '1px solid var(--border-color, #e2e8f0)',
              borderRadius: '6px',
              marginBottom: '1rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <FileText size={18} className="text-primary" />
              <div>
                <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>Plantilla Oficial CSV para Horarios</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  Formato: codigo_asignatura, seccion, turno, vacantes, dia_semana, hora_inicio, hora_fin, aula
                </div>
              </div>
            </div>
            <a
              href="/plantilla_horarios_unfv.csv"
              download="plantilla_horarios_unfv.csv"
              className="btn btn-sm btn-outline"
              style={{ display: 'flex', alignItems: 'center', gap: '5px', textDecoration: 'none', whiteSpace: 'nowrap' }}
            >
              <Download size={14} /> Descargar Plantilla
            </a>
          </div>

          {/* Modo de Entrada: Archivo o Texto */}
          <div style={{ display: 'flex', gap: '10px', marginBottom: '0.75rem' }}>
            <button
              type="button"
              className={`btn btn-sm ${inputMode === 'file' ? 'btn-primary' : 'btn-outline'}`}
              onClick={() => setInputMode('file')}
            >
              Subir Archivo (.csv)
            </button>
            <button
              type="button"
              className={`btn btn-sm ${inputMode === 'text' ? 'btn-primary' : 'btn-outline'}`}
              onClick={() => setInputMode('text')}
            >
              Pegar Texto CSV
            </button>
          </div>

          {inputMode === 'file' ? (
            <div className="form-group" style={{ marginBottom: '1rem' }}>
              <label
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  padding: '2rem 1rem',
                  border: '2px dashed var(--border-color, #cbd5e1)',
                  borderRadius: '8px',
                  cursor: 'pointer',
                  backgroundColor: file ? '#f0fdf4' : 'transparent',
                }}
              >
                <UploadCloud size={32} style={{ color: file ? '#16a34a' : 'var(--text-muted)', marginBottom: '8px' }} />
                <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>
                  {file ? file.name : 'Haz clic o arrastra tu archivo CSV aquí'}
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                  {file ? `${(file.size / 1024).toFixed(1)} KB` : 'Archivos exportados desde Excel o software de horarios (.csv)'}
                </span>
                <input
                  type="file"
                  accept=".csv,text/csv,application/vnd.ms-excel"
                  onChange={handleFileChange}
                  style={{ display: 'none' }}
                />
              </label>
            </div>
          ) : (
            <div className="form-group" style={{ marginBottom: '1rem' }}>
              <textarea
                className="form-control"
                rows={7}
                placeholder={`codigo_asignatura,seccion,turno,vacantes,dia_semana,hora_inicio,hora_fin,aula\nSI-101,A,Mañana,30,LUNES,08:00,09:40,A1-1\nSI-102,A,Mañana,30,LUNES,09:40,11:20,A1-1`}
                value={csvText}
                onChange={(e) => setCsvText(e.target.value)}
                style={{ fontFamily: 'monospace', fontSize: '0.82rem' }}
              />
            </div>
          )}

          {/* Opciones adicionales */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '1.25rem' }}>
            <input
              type="checkbox"
              id="chkCrearAulas"
              checked={crearAulas}
              onChange={(e) => setCrearAulas(e.target.checked)}
              style={{ cursor: 'pointer' }}
            />
            <label htmlFor="chkCrearAulas" style={{ fontSize: '0.85rem', cursor: 'pointer' }}>
              Crear aulas automáticamente si no están registradas en el sistema (ej. A1-1, LAB-101)
            </label>
          </div>

          <div className="badge badge-info" style={{ display: 'flex', gap: '8px', padding: '0.75rem', width: '100%', fontSize: '0.8rem' }}>
            <Layers size={18} style={{ flexShrink: 0 }} />
            <div>
              <strong>Nota sobre Docentes:</strong> Los horarios importados se crearán inicialmente sin docente asignado, permitiendo al Consejo de Facultad y Directores asignar docentes individualmente desde el botón <em>"Asignar Docente"</em> en el panel.
            </div>
          </div>
        </div>

        <div className="modal-footer" style={{ display: 'flex', justifyContent: 'space-between' }}>
          <button
            type="button"
            className="btn btn-outline"
            onClick={onClose}
            disabled={loading}
          >
            Cerrar
          </button>

          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => handleEjecutar(true)}
              disabled={loading || (inputMode === 'file' && !file) || (inputMode === 'text' && !csvText.trim())}
            >
              {loading ? 'Validando...' : 'Validar Datos'}
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => handleEjecutar(false)}
              disabled={loading || (inputMode === 'file' && !file) || (inputMode === 'text' && !csvText.trim())}
              style={{ display: 'flex', alignItems: 'center', gap: '6px' }}
            >
              <UploadCloud size={16} />
              {loading ? 'Importando...' : 'Importar Horarios'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
