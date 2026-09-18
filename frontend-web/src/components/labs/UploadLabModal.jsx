import React, { useState, useRef } from 'react';
import { 
  UploadCloud, 
  FileText, 
  FileImage, 
  X, 
  Loader2, 
  CheckCircle2, 
  AlertCircle,
  Microscope,
  Calendar,
  Building
} from 'lucide-react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../ui/ToastProvider';

export default function UploadLabModal({ isOpen, onClose, order, onSuccess, uploaderRole = 'patient' }) {
  const { addToast } = useToast();
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [notes, setNotes] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef(null);

  if (!order) return null;

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileSelected(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  };

  const handleFileSelected = (selected) => {
    const validExtensions = ['pdf', 'png', 'jpg', 'jpeg', 'doc', 'docx'];
    const ext = selected.name.split('.').pop().toLowerCase();

    if (!validExtensions.includes(ext)) {
      addToast('Please upload a PDF or image file (PDF, PNG, JPG).', 'error');
      return;
    }

    if (selected.size > 15 * 1024 * 1024) {
      addToast('File size exceeds the 15MB limit.', 'error');
      return;
    }

    setFile(selected);
    if (selected.type.startsWith('image/')) {
      const reader = new FileReader();
      reader.onload = (ev) => setPreviewUrl(ev.target.result);
      reader.readAsDataURL(selected);
    } else {
      setPreviewUrl(null);
    }
  };

  const clearFile = () => {
    setFile(null);
    setPreviewUrl(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      addToast('Please select a file to upload.', 'error');
      return;
    }

    setIsUploading(true);
    try {
      const res = await FrontendAPI.uploadLabOrderResult(order.id, file, notes);
      addToast('Laboratory result uploaded successfully!', 'success');
      if (onSuccess) {
        onSuccess(res.order || {
          ...order,
          status: 'completed',
          resultUrl: res.resultUrl,
          resultFilename: res.resultFilename || file.name,
          resultNotes: notes,
          resultUploadedAt: new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })
        });
      }
      clearFile();
      setNotes('');
      onClose();
    } catch (err) {
      console.error("Upload error:", err);
      addToast(err.message || 'Failed to upload laboratory result.', 'error');
    } finally {
      setIsUploading(false);
    }
  };

  const isPdf = file && (file.name.toLowerCase().endsWith('.pdf') || file.type === 'application/pdf');

  return (
    <Modal 
      isOpen={isOpen} 
      onClose={isUploading ? () => {} : onClose} 
      title="Upload Laboratory Result" 
      width="max-w-xl"
    >
      <form onSubmit={handleSubmit} className="p-6 space-y-5">
        
        {/* Target Lab Order Summary */}
        <div className="bg-slate-50 dark:bg-slate-800/80 p-4 rounded-xl border border-slate-200 dark:border-slate-700/70 flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-xl bg-purple-100 dark:bg-purple-950/60 text-purple-600 dark:text-purple-300 flex items-center justify-center flex-shrink-0 mt-0.5">
              <Microscope size={20} />
            </div>
            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-purple-600 dark:text-purple-400">
                Target Lab Request
              </span>
              <h4 className="text-base font-bold text-slate-800 dark:text-slate-100">
                {order.details || order.name || order.type}
              </h4>
              <p className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1.5 mt-1">
                <Calendar size={13} />
                Ordered on: {order.date || 'Recent Visit'}
                {order.doctorName && ` • By ${order.doctorName}`}
              </p>
            </div>
          </div>

          <span className={`px-2.5 py-1 rounded text-xs font-bold ${
            order.priority?.toLowerCase() === 'stat'
              ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300'
              : 'bg-blue-100 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300'
          }`}>
            {order.priority || 'Routine'}
          </span>
        </div>

        {/* File Dropzone */}
        <div>
          <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">
            Attach Document or Scanned Result (PDF, PNG, JPG)
          </label>

          {!file ? (
            <div
              onDragEnter={handleDrag}
              onDragLeave={handleDrag}
              onDragOver={handleDrag}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all ${
                dragActive 
                  ? 'border-primary bg-primary/5 dark:bg-primary/10 scale-[0.99]' 
                  : 'border-slate-200 dark:border-slate-700 hover:border-primary/50 hover:bg-slate-50 dark:hover:bg-slate-800/50'
              }`}
            >
              <input 
                ref={fileInputRef}
                type="file" 
                accept=".pdf,.png,.jpg,.jpeg,.doc,.docx" 
                className="hidden" 
                onChange={handleFileChange}
              />
              <div className="w-12 h-12 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-400 flex items-center justify-center mx-auto mb-3">
                <UploadCloud size={24} className="text-primary" />
              </div>
              <p className="text-sm font-bold text-slate-700 dark:text-slate-200">
                Click to browse or drag and drop your file here
              </p>
              <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">
                Supported formats: PDF, PNG, JPG, JPEG (Max 15MB)
              </p>
            </div>
          ) : (
            <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/80 shadow-sm flex items-center justify-between gap-4">
              <div className="flex items-center gap-3 overflow-hidden">
                <div className="w-10 h-10 rounded-lg bg-primary/10 text-primary flex items-center justify-center flex-shrink-0">
                  {isPdf ? <FileText size={20} /> : <FileImage size={20} />}
                </div>
                <div className="overflow-hidden">
                  <p className="text-sm font-bold text-slate-800 dark:text-slate-100 truncate">
                    {file.name}
                  </p>
                  <p className="text-xs text-slate-400">
                    {(file.size / (1024 * 1024)).toFixed(2)} MB • {file.type || 'Document'}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                {previewUrl && (
                  <img 
                    src={previewUrl} 
                    alt="Preview" 
                    className="w-10 h-10 object-cover rounded-lg border border-slate-200" 
                  />
                )}
                <button
                  type="button"
                  onClick={clearFile}
                  disabled={isUploading}
                  className="p-1.5 text-slate-400 hover:text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded-lg transition-colors"
                  title="Remove file"
                >
                  <X size={18} />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Optional Notes / Facility */}
        <div>
          <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
            <Building size={14} className="text-slate-400" />
            Lab Clinic / Remarks (Optional)
          </label>
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="e.g. Quest Diagnostics, Fasting 10 hrs, Normal values reported"
            disabled={isUploading}
            className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-sm text-slate-800 dark:text-slate-100 outline-none focus:ring-2 focus:ring-primary/20 transition-all"
          />
        </div>

        {/* Action Buttons */}
        <div className="flex justify-end items-center gap-3 pt-4 border-t border-slate-100 dark:border-slate-700/60">
          <button
            type="button"
            onClick={onClose}
            disabled={isUploading}
            className="px-4 py-2 text-sm font-semibold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl transition-colors"
          >
            Cancel
          </button>

          <button
            type="submit"
            disabled={!file || isUploading}
            className={`flex items-center gap-2 px-5 py-2.5 rounded-xl font-bold text-sm text-white transition-all shadow-md ${
              !file || isUploading
                ? 'bg-slate-300 dark:bg-slate-700 cursor-not-allowed text-slate-500'
                : 'bg-primary hover:bg-primary/90 shadow-primary/25'
            }`}
          >
            {isUploading ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                Uploading & Saving...
              </>
            ) : (
              <>
                <UploadCloud size={16} />
                Upload Lab Result
              </>
            )}
          </button>
        </div>

      </form>
    </Modal>
  );
}
