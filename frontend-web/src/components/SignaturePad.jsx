import { useRef, useState, useEffect, useCallback } from 'react';
import { PenLine, Upload, Trash2, RotateCcw, Check, Info } from 'lucide-react';

/**
 * SignaturePad — Draw or Upload a signature.
 * Props:
 *   onSave(dataUrl: string, file: File|null) — called when user confirms
 *   existingUrl: string — existing signature URL to preview
 *   onCancel() — called when user cancels
 */
export default function SignaturePad({ onSave, existingUrl, onCancel, saveLabel = 'Save Signature' }) {
  const [activeTab, setActiveTab] = useState('draw');
  const [uploadPreview, setUploadPreview] = useState(null);
  const [uploadFile, setUploadFile] = useState(null);
  const [error, setError] = useState('');
  const canvasRef = useRef(null);
  const isDrawing = useRef(false);
  const lastPos = useRef({ x: 0, y: 0 });
  const history = useRef([]);

  const getCanvas = () => canvasRef.current;
  const getCtx = () => getCanvas()?.getContext('2d');

  const initCanvas = useCallback(() => {
    const canvas = getCanvas();
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    ctx.strokeStyle = '#1e293b';
    ctx.lineWidth = 2.5;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
  }, []);

  useEffect(() => { initCanvas(); }, [initCanvas, activeTab]);

  const getPos = (e, canvas) => {
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    if (e.touches) {
      return {
        x: (e.touches[0].clientX - rect.left) * scaleX,
        y: (e.touches[0].clientY - rect.top) * scaleY
      };
    }
    return {
      x: (e.clientX - rect.left) * scaleX,
      y: (e.clientY - rect.top) * scaleY
    };
  };

  const startDraw = (e) => {
    e.preventDefault();
    const canvas = getCanvas();
    if (!canvas) return;
    history.current.push(getCtx().getImageData(0, 0, canvas.width, canvas.height));
    isDrawing.current = true;
    lastPos.current = getPos(e, canvas);
  };

  const draw = (e) => {
    e.preventDefault();
    if (!isDrawing.current) return;
    const canvas = getCanvas();
    const ctx = getCtx();
    const pos = getPos(e, canvas);
    ctx.beginPath();
    ctx.moveTo(lastPos.current.x, lastPos.current.y);
    ctx.lineTo(pos.x, pos.y);
    ctx.stroke();
    lastPos.current = pos;
  };

  const stopDraw = (e) => { e?.preventDefault(); isDrawing.current = false; };

  const clearCanvas = () => {
    const canvas = getCanvas();
    if (!canvas) return;
    getCtx().clearRect(0, 0, canvas.width, canvas.height);
    history.current = [];
  };

  const undoCanvas = () => {
    if (history.current.length === 0) return;
    getCtx().putImageData(history.current.pop(), 0, 0);
  };

  const validateDrawing = () => {
    const canvas = getCanvas();
    if (!canvas) return 'Please draw your signature first.';
    const { width, height } = canvas;
    const { data } = getCtx().getImageData(0, 0, width, height);
    let hasInk = false;
    for (let pixel = 0; pixel < width * height; pixel++) {
      if (!data[pixel * 4 + 3]) continue;
      hasInk = true;
      const x = pixel % width;
      const y = Math.floor(pixel / width);
      if (x === 0 || y === 0 || x === width - 1 || y === height - 1) {
        return 'The signature touches the edge and may be cut off. Draw it again with space on all sides.';
      }
    }
    return hasInk ? '' : 'Please draw your signature first.';
  };

  const removeBackgroundFromImage = (imageSrc, callback) => {
    const img = new Image();
    img.crossOrigin = 'Anonymous';
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = img.width;
      canvas.height = img.height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(img, 0, 0);

      const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
      const data = imgData.data;

      for (let i = 0; i < data.length; i += 4) {
        const r = data[i];
        const g = data[i + 1];
        const b = data[i + 2];

        // Soft alpha calculation based on pixel brightness
        const brightness = (r + g + b) / 3;

        if (brightness > 190) {
          // Light paper / background becomes transparent
          data[i + 3] = 0;
        } else if (brightness > 140) {
          // Gradual smooth fade for edges / soft shadows
          data[i + 3] = Math.floor((190 - brightness) * 4);
        } else {
          // Keep dark ink pixels crisp with original tone preserved
          data[i + 3] = 255;
        }
      }

      ctx.putImageData(imgData, 0, 0);
      const transparentDataUrl = canvas.toDataURL('image/png');

      fetch(transparentDataUrl)
        .then(res => res.blob())
        .then(blob => {
          const cleanFile = new File([blob], 'signature_clean.png', { type: 'image/png' });
          callback(transparentDataUrl, cleanFile);
        })
        .catch(() => callback(transparentDataUrl, null));
    };
    img.src = imageSrc;
  };

  const [autoCleanPaper, setAutoCleanPaper] = useState(true);

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setError('');
    if (!['image/png','image/jpeg','image/webp'].includes(file.type) || file.size > 2 * 1024 * 1024) {
      setError('Choose a PNG, JPEG or WebP image of 2 MB or smaller.');
      return;
    }
    const reader = new FileReader();
    reader.onload = (ev) => {
      if (autoCleanPaper) {
        removeBackgroundFromImage(ev.target.result, (cleanDataUrl, cleanFile) => {
          setUploadPreview(cleanDataUrl);
          setUploadFile(cleanFile || file);
        });
      } else {
        setUploadPreview(ev.target.result);
        setUploadFile(file);
      }
    };
    reader.readAsDataURL(file);
  };

  const handleSave = () => {
    setError('');
    if (activeTab === 'draw') {
      const drawingError = validateDrawing();
      if (drawingError) { setError(drawingError); return; }
      onSave(getCanvas().toDataURL('image/png'), null);
    } else {
      if (!uploadFile || !uploadPreview) { setError('Please select a new signature image first.'); return; }
      onSave(uploadPreview, uploadFile);
    }
  };

  return (
    <div className="rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-xl overflow-hidden w-full max-w-lg mx-auto">
      {error && <p role="alert" className="m-4 rounded-xl bg-slate-50 p-3 text-xs text-slate-800 dark:bg-slate-900/20 dark:text-slate-200">{error}</p>}
      {/* Tab Header */}
      <div className="flex border-b border-slate-200 dark:border-slate-700">
        {[{ id: 'draw', label: 'Draw Signature', icon: PenLine }, { id: 'upload', label: 'Upload Image', icon: Upload }].map(({ id, label, icon: Icon }) => (
          <button key={id} type="button" onClick={() => setActiveTab(id)}
            className={`flex-1 flex items-center justify-center gap-2 py-3.5 text-sm font-bold transition-colors ${activeTab === id ? 'bg-primary/10 text-primary border-b-2 border-primary' : 'text-slate-500 hover:text-slate-700 dark:hover:text-slate-300'}`}>
            <Icon size={16} /> {label}
          </button>
        ))}
      </div>

      {/* Draw Tab */}
      {activeTab === 'draw' && (
        <div className="p-4">
          <p className="text-xs text-slate-500 mb-3 text-center">Draw your full signature and leave space on all sides.</p>
          <div className="relative rounded-xl border-2 border-dashed border-slate-300 dark:border-slate-600 bg-slate-50 dark:bg-slate-900/50 overflow-hidden" style={{ cursor: 'crosshair' }}>
            <canvas
              ref={canvasRef}
              width={480} height={160}
              className="w-full h-40 touch-none"
              style={{ backgroundColor: '#fff' }}
              aria-label="Draw your document signature"
              onMouseDown={startDraw} onMouseMove={draw} onMouseUp={stopDraw} onMouseLeave={stopDraw}
              onTouchStart={startDraw} onTouchMove={draw} onTouchEnd={stopDraw}
            />
            <div className="absolute bottom-2 left-1/2 -translate-x-1/2 text-[10px] text-slate-300 dark:text-slate-600 pointer-events-none select-none">Sign here</div>
          </div>
          <div className="flex gap-2 mt-3 justify-end">
            <button type="button" onClick={undoCanvas} className="flex items-center gap-1 px-3 py-1.5 text-xs font-bold text-slate-600 dark:text-slate-300 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 rounded-lg transition-colors">
              <RotateCcw size={13} /> Undo
            </button>
            <button type="button" onClick={clearCanvas} className="flex items-center gap-1 px-3 py-1.5 text-xs font-bold text-rose-600 bg-rose-50 hover:bg-rose-100 rounded-lg transition-colors">
              <Trash2 size={13} /> Clear
            </button>
          </div>
        </div>
      )}

      {/* Upload Tab */}
      {activeTab === 'upload' && (
        <div className="p-4">
          <div className="mb-3 p-3 bg-slate-50 dark:bg-slate-950/40 border border-slate-200 dark:border-slate-800/60 rounded-xl flex items-start gap-2 text-xs text-slate-800 dark:text-slate-300">
            <Info size={16} className="text-slate-600 dark:text-slate-400 shrink-0 mt-0.5" />
            <span><strong>Requirement:</strong> Please ensure your photo is taken on a <strong>clean white paper background</strong> with bright lighting. Dark shadows or colored paper will cause display errors.</span>
          </div>

          {(uploadPreview || existingUrl) && (
            <div className="mb-4 p-3 bg-slate-50 dark:bg-slate-900/40 border border-slate-200 dark:border-slate-700 rounded-xl flex justify-center">
              <img src={uploadPreview || existingUrl} alt="Signature preview" className="h-20 object-contain" />
            </div>
          )}
          <label className="flex flex-col items-center justify-center w-full h-28 border-2 border-dashed border-slate-300 dark:border-slate-600 rounded-xl cursor-pointer bg-slate-50 dark:bg-slate-900/40 hover:bg-slate-100 dark:hover:bg-slate-800/60 transition-colors">
            <Upload size={22} className="text-slate-400 mb-2" />
            <span className="text-sm font-semibold text-slate-500">Click to select an image</span>
            <span className="text-xs text-slate-400 mt-1">PNG, JPG — transparent background preferred</span>
            <input type="file" aria-label="Signature image" accept="image/png,image/jpeg,image/webp" onChange={handleFileChange} className="hidden" />
          </label>
          <div className="mt-3 flex items-center justify-between px-1">
            <label className="flex items-center gap-2 cursor-pointer text-xs font-semibold text-slate-600 dark:text-slate-300 select-none">
              <input 
                type="checkbox" 
                checked={autoCleanPaper} 
                onChange={(e) => setAutoCleanPaper(e.target.checked)} 
                className="w-4 h-4 rounded-sm border-slate-300 text-primary focus:ring-primary"
              />
              Auto-remove paper background
            </label>
          </div>
        </div>
      )}

      {/* Action Buttons */}
      <div className="flex justify-between items-center px-4 pb-4 gap-3">
        <button type="button" onClick={onCancel}
          className="px-4 py-2 text-sm font-bold text-slate-600 dark:text-slate-300 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 rounded-xl transition-colors">
          Cancel
        </button>
        <button type="button" onClick={handleSave}
          className="flex items-center gap-2 px-5 py-2 text-sm font-bold text-white bg-primary hover:bg-primary/90 rounded-xl shadow-md shadow-primary/20 transition-colors">
          <Check size={16} /> {saveLabel}
        </button>
      </div>
    </div>
  );
}
