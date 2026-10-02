import React, { useState, useEffect } from 'react';
import { 
  FileSignature, 
  Download, 
  Pill, 
  Microscope, 
  Calendar, 
  User, 
  Search, 
  ChevronDown, 
  ChevronUp, 
  FileText,
  Clock,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  ClipboardList,
  Loader2,
  Stethoscope,
  UploadCloud,
  Eye,
  FileCheck
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { FrontendAPI } from '../../services/api';
import { sanitizeHtml } from '../../utils/sanitize';
import { formatClinicalAge } from '../../utils/clinicalFormatters';
import PrescriptionNotePad from '../../components/consultations/PrescriptionNotePad';
import UploadLabModal from '../../components/labs/UploadLabModal';

export default function PatientOrders() {
  const { currentUser, userProfile } = useAuth();
  const [loading, setLoading] = useState(true);
  const [consultationCards, setConsultationCards] = useState([]);
  const [expandedCards, setExpandedCards] = useState({});
  const [patientProfile, setPatientProfile] = useState(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedLabForUpload, setSelectedLabForUpload] = useState(null);

  const handleLabUploadSuccess = (updatedOrder) => {
    setConsultationCards(prevCards => 
      prevCards.map(c => ({
        ...c,
        labRequests: c.labRequests.map(l => l.id === updatedOrder.id ? { ...l, ...updatedOrder } : l)
      }))
    );
  };

  const handleViewResult = (fileUrl) => {
    if (!fileUrl) {
      alert("No file attachment found for this laboratory result.");
      return;
    }
    FrontendAPI.viewDocument(fileUrl);
  };

  useEffect(() => {
    let isMounted = true;
    async function loadPatientRecords() {
      if (!currentUser || !currentUser.uid) {
        if (isMounted) setLoading(false);
        return;
      }

      try {
        const [ordersRes, consultationsRes] = await Promise.all([
          FrontendAPI.getOrders(),
          FrontendAPI.getConsultations(currentUser.uid)
        ]);

        if (!isMounted) return;

        // Use patient profile from auth context
        const pProf = userProfile || { 
          id: currentUser.uid, 
          name: currentUser.displayName || 'Patient', 
          email: currentUser.email 
        };
        setPatientProfile(pProf);

        const patientIds = [currentUser.uid, pProf?.id, pProf?.patientId].filter(Boolean);

        // Filter orders for this patient
        const myOrders = ordersRes.filter(o => 
          patientIds.includes(o.patientId) || 
          o.patient === currentUser.displayName || 
          o.patient === currentUser.email ||
          (pProf && o.patient === pProf.name)
        );

        // Map consultations into Consultation Cards
        const cardMap = {};

        // 1. First populate with actual Consultations
        (consultationsRes || []).forEach(cons => {
          const cardId = cons.id || `cons-${cons.created_at || Math.random()}`;
          const dateStr = cons.created_at 
            ? new Date(cons.created_at).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })
            : cons.date || 'Recent Visit';

          cardMap[cardId] = {
            id: cardId,
            date: dateStr,
            doctorName: cons.doctorName || cons.doctor || 'Dr. Healthcare Provider',
            doctorRole: 'Attending Physician',
            finalDiagnosis: cons.finalDiagnosis || cons.diagnosis || '',
            soap: cons.soap || {},
            prescriptions: [],
            labRequests: [],
            legacyOrders: []
          };
        });

        // 2. Attach orders to their consultation cards using STRICT consultationId matching.
        // Only fall back to a virtual card keyed by consultationId+doctor (never by date alone),
        // so orders from different consultations on the same day are never mixed.
        myOrders.forEach(order => {
          const orderConsId = order.consultationId;

          let targetCardId = null;

          // Prefer strict consultationId match
          if (orderConsId && cardMap[orderConsId]) {
            targetCardId = orderConsId;
          } else if (orderConsId) {
            // consultationId exists but no matching consultation card yet — create a virtual card
            targetCardId = `virtual-consid-${orderConsId}`;
            if (!cardMap[targetCardId]) {
              cardMap[targetCardId] = {
                id: targetCardId,
                date: order.date || 'Recent Visit',
                doctorName: order.doctorName || order.doctor || 'Attending Physician',
                doctorRole: 'Attending Physician',
                finalDiagnosis: '',
                soap: {},
                prescriptions: [],
                labRequests: [],
                legacyOrders: []
              };
            }
          } else {
            // No consultationId at all — create a virtual card keyed by doctor+date (last resort)
            const orderDate = order.date || 'Recent Visit';
            const doctorKey = order.doctorName || order.doctor || 'unknown';
            targetCardId = `virtual-${orderDate}-${doctorKey}`;
            if (!cardMap[targetCardId]) {
              cardMap[targetCardId] = {
                id: targetCardId,
                date: orderDate,
                doctorName: doctorKey,
                doctorRole: 'Attending Physician',
                finalDiagnosis: '',
                soap: {},
                prescriptions: [],
                labRequests: [],
                legacyOrders: []
              };
            }
          }

          const card = cardMap[targetCardId];
          if (order.type === 'Prescription') {
            card.prescriptions.push(order);
          } else if (order.type === 'Laboratory Request' || order.type === 'Lab' || order.type === 'Lab Test') {
            card.labRequests.push(order);
          } else {
            card.legacyOrders.push(order);
          }
        });

        // Convert to array and filter out empty virtual cards with no orders and no soap
        const cardsArray = Object.values(cardMap).filter(card => 
          card.prescriptions.length > 0 || 
          card.labRequests.length > 0 || 
          card.legacyOrders.length > 0 || 
          card.finalDiagnosis || 
          card.soap?.assessment
        );

        // Sort most recent first
        cardsArray.sort((a, b) => new Date(b.date) - new Date(a.date));

        setConsultationCards(cardsArray);

        // Default expand the first card
        if (cardsArray.length > 0) {
          setExpandedCards({ [cardsArray[0].id]: true });
        }

        setLoading(false);
      } catch (err) {
        console.error("Failed to load patient consultation cards:", err);
        if (isMounted) setLoading(false);
      }
    }

    loadPatientRecords();
    return () => { isMounted = false; };
  }, [currentUser]);

  const toggleCard = (cardId) => {
    setExpandedCards(prev => ({ ...prev, [cardId]: !prev[cardId] }));
  };

  const handleDownloadPDF = async () => {
    try {
      // Find the latest prescription PDF URL from patient's consultation cards
      let targetPdf = null;
      for (const card of consultationCards) {
        const rxWithPdf = card.prescriptions.find(p => p.pdfUrl);
        if (rxWithPdf) {
          targetPdf = rxWithPdf.pdfUrl;
          break;
        }
      }

      if (targetPdf) {
        FrontendAPI.viewDocument(targetPdf);
      } else {
        const html2pdf = (await import('html2pdf.js')).default;
        const element = document.getElementById('pdf-content-orders');
        html2pdf().set({
          margin: 0.5,
          filename: 'Doctors_Prescription_Note.pdf',
          html2canvas: { scale: 2 },
          jsPDF: { format: 'letter', orientation: 'portrait' }
        }).from(element).save();
      }
    } catch (e) {
      console.error("PDF generation error:", e);
      alert("Failed to view PDF. Please try again.");
    }
  };

  // Filter cards based on search term
  const filteredCards = consultationCards.filter(card => {
    if (!searchTerm) return true;
    const term = searchTerm.toLowerCase();
    const docMatch = card.doctorName.toLowerCase().includes(term);
    const diagMatch = card.finalDiagnosis.toLowerCase().includes(term);
    const dateMatch = card.date.toLowerCase().includes(term);
    const rxMatch = card.prescriptions.some(p => p.details?.toLowerCase().includes(term) || (p.medications && p.medications.some(m => m.name?.toLowerCase().includes(term))));
    const labMatch = card.labRequests.some(l => l.details?.toLowerCase().includes(term) || l.name?.toLowerCase().includes(term));
    return docMatch || diagMatch || dateMatch || rxMatch || labMatch;
  });

  if (loading) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-slate-400 min-h-[60vh]">
        <Loader2 className="animate-spin mb-4 text-primary" size={36} />
        <p className="font-bold text-slate-600 dark:text-slate-300">Loading Doctor Consultation Records...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-5xl mx-auto pb-16">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-3">
            <FileSignature className="text-primary" size={32} />
            Doctor's Orders & Prescriptions
          </h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">
            Grouped by Consultation Sessions — View Doctor's Notes, Prescriptions, and Laboratory Requests.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button 
            onClick={handleDownloadPDF} 
            className="flex items-center gap-2 px-4 py-2.5 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all font-bold text-sm shadow-md shadow-primary/20"
          >
            <Download size={16} /> Download Records PDF
          </button>
        </div>
      </div>

      {/* Search Bar */}
      <div className="relative">
        <Search className="absolute left-4 top-3.5 text-slate-400" size={18} />
        <input 
          type="text" 
          placeholder="Search by Doctor name, diagnosis, medication, or test name..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700/60 rounded-2xl pl-11 pr-4 py-3 text-sm text-slate-800 dark:text-slate-100 outline-none focus:ring-2 focus:ring-primary/20 transition-all shadow-sm"
        />
      </div>

      <div id="pdf-content-orders" className="space-y-6">
        {filteredCards.length === 0 ? (
          <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 p-12 text-center">
            <FileSignature className="mx-auto h-12 w-12 text-slate-300 dark:text-slate-500 mb-4" />
            <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-2">No Consultation Records Found</h3>
            <p className="text-slate-500 dark:text-slate-400 max-w-md mx-auto">
              {searchTerm ? 'No records match your search filter.' : 'You have no recorded doctor consultations or prescription orders yet.'}
            </p>
          </div>
        ) : (
          filteredCards.map((card, idx) => {
            const isExpanded = expandedCards[card.id] ?? (idx === 0);
            
            // Sort prescriptions newest-first so the latest doctor Rx is always selected
            const sortedPrescriptions = [...card.prescriptions].sort((a, b) => {
              const tsA = a.prescriptionId ? parseInt(a.prescriptionId.replace('RX-', ''), 10) : 0;
              const tsB = b.prescriptionId ? parseInt(b.prescriptionId.replace('RX-', ''), 10) : 0;
              return tsB - tsA;
            });

            // Find the primary prescription: latest one that has a generated PDF (the official doctor's Rx)
            const pdfOrder = sortedPrescriptions.find(p => p.pdfUrl) || sortedPrescriptions[0];

            // Use ONLY the medications from the official PDF prescription order.
            // This ensures the UI note shows EXACTLY the same content as the downloaded PDF.
            let displayMedications = [];
            if (pdfOrder) {
              if (pdfOrder.medications && pdfOrder.medications.length > 0) {
                displayMedications = pdfOrder.medications;
              } else if (pdfOrder.details) {
                displayMedications = pdfOrder.details.split(/;|\n/).map(s => s.trim()).filter(Boolean)
                  .map(item => ({ name: item, dosage: '', frequency: '', duration: '', sig: item }));
              }
            }

            // Badge count: total meds for header display
            const allMedications = [];
            card.prescriptions.forEach(p => {
              if (p.medications && p.medications.length > 0) allMedications.push(...p.medications);
            });

            return (
              <div 
                key={card.id} 
                className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/70 overflow-hidden transition-all duration-300 hover:shadow-md"
              >
                {/* Consultation Card Header */}
                <div 
                  onClick={() => toggleCard(card.id)}
                  className="p-5 bg-gradient-to-r from-slate-50 to-blue-50/30 dark:from-slate-800 dark:to-slate-800/80 border-b border-slate-100 dark:border-slate-700/60 flex flex-wrap items-center justify-between gap-4 cursor-pointer select-none"
                >
                  <div className="flex items-center gap-4">
                    <div className="w-12 h-12 rounded-2xl bg-primary/10 text-primary flex items-center justify-center font-bold">
                      <Stethoscope size={24} />
                    </div>
                    <div>
                      <div className="flex items-center gap-3 flex-wrap">
                        <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">
                          {card.doctorName}
                        </h2>
                        {card.finalDiagnosis && (
                          <span className="px-3 py-1 bg-emerald-100 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300 rounded-full text-xs font-bold border border-emerald-200 dark:border-emerald-800/40">
                            Diagnosis: {card.finalDiagnosis}
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 flex items-center gap-2 font-medium">
                        <Calendar size={14} className="text-slate-400" />
                        {card.date} • Medical Consultation Record
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    <div className="flex gap-2">
                      {allMedications.length > 0 && (
                        <span className="px-2.5 py-1 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300 rounded-lg text-xs font-bold flex items-center gap-1">
                          <Pill size={13} /> {allMedications.length} Prescriptions
                        </span>
                      )}
                      {card.labRequests.length > 0 && (
                        <span className="px-2.5 py-1 bg-purple-50 text-purple-700 dark:bg-purple-950/40 dark:text-purple-300 rounded-lg text-xs font-bold flex items-center gap-1">
                          <Microscope size={13} /> {card.labRequests.length} Labs
                        </span>
                      )}
                    </div>
                    <button className="p-2 text-slate-400 hover:text-slate-600 dark:text-slate-400 rounded-lg transition-colors">
                      {isExpanded ? <ChevronUp size={20} /> : <ChevronDown size={20} />}
                    </button>
                  </div>
                </div>

                {/* Expanded Card Content */}
                {isExpanded && (
                  <div className="p-6 space-y-6 animate-in fade-in duration-300">
                    
                    {/* Doctor's Assessment & Clinical Plan (if available) */}
                    {(card.soap?.assessment || card.soap?.plan) && (
                      <div className="bg-slate-50/70 dark:bg-slate-900/40 p-4 rounded-xl border border-slate-100 dark:border-slate-700/60">
                        <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2 flex items-center gap-2">
                          <ClipboardList size={14} className="text-primary" />
                          Doctor's Assessment & Clinical Plan
                        </h4>
                        {card.soap.assessment && (
                          <div className="text-sm text-slate-700 dark:text-slate-300 mb-2">
                            <strong>Assessment:</strong> <span dangerouslySetInnerHTML={{ __html: sanitizeHtml(card.soap.assessment) }} />
                          </div>
                        )}
                        {card.soap.plan && (
                          <div className="text-sm text-slate-700 dark:text-slate-300">
                            <strong>Management Plan:</strong> <span dangerouslySetInnerHTML={{ __html: sanitizeHtml(card.soap.plan) }} />
                          </div>
                        )}
                      </div>
                    )}

                    {/* SECTION 1: DOCTOR'S PRESCRIPTION NOTE — linked to the official issued Rx */}
                    {displayMedications.length > 0 ? (
                      <PrescriptionNotePad 
                        doctorName={pdfOrder?.doctorName || card.doctorName}
                        specialty="Internal Medicine"
                        date={pdfOrder?.date || card.date}
                        rxId={pdfOrder?.prescriptionId || pdfOrder?.id || `RX-${card.id.substring(0, 10).toUpperCase()}`}
                        patientName={pdfOrder?.patient || patientProfile?.name || currentUser?.displayName || 'Patient'}
                        patientId={patientProfile?.mrn || 'N/A'}
                        patientAge={formatClinicalAge(patientProfile) || patientProfile?.age || '--'}
                        patientGender={patientProfile?.gender || '--'}
                        medications={displayMedications}
                        pdfUrl={pdfOrder?.pdfUrl}
                        showDownloadButton={true}
                        signatureUrl={pdfOrder?.signatureUrl || null}
                      />
                    ) : (
                      <div className="p-6 text-center text-slate-400 italic bg-white dark:bg-slate-800/50 rounded-xl border border-slate-200 dark:border-slate-700 text-sm">
                        No prescription medications were issued during this consultation.
                      </div>
                    )}

                    {/* SECTION 2: LABORATORY REQUESTS FOR THIS CONSULTATION */}
                    {card.labRequests.length > 0 && (
                      <div className="bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-slate-200 dark:border-slate-700 p-5">
                        <div className="flex items-center justify-between mb-3">
                          <h4 className="text-sm font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
                            <Microscope className="text-purple-600" size={18} />
                            Laboratory Requests ({card.labRequests.length})
                          </h4>
                          <span className="text-xs text-slate-500 dark:text-slate-400">
                            Upload your lab reports once tests are completed
                          </span>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          {card.labRequests.map(lab => {
                            const hasResult = Boolean(lab.resultUrl);
                            return (
                              <div 
                                key={lab.id} 
                                className="bg-white dark:bg-slate-800 p-4 rounded-xl border border-slate-200 dark:border-slate-700/70 flex flex-col justify-between gap-3 shadow-sm hover:border-purple-200 dark:hover:border-purple-800/60 transition-all"
                              >
                                <div className="flex justify-between items-start gap-2">
                                  <div>
                                    <div className="flex items-center gap-2 flex-wrap">
                                      <h5 className="font-bold text-slate-800 dark:text-slate-100 text-sm">
                                        {lab.details || lab.name}
                                      </h5>
                                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                        lab.priority?.toLowerCase() === 'stat' 
                                          ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300' 
                                          : 'bg-blue-100 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300'
                                      }`}>
                                        {lab.priority || 'Routine'}
                                      </span>
                                    </div>
                                    <span className="text-xs text-slate-500 dark:text-slate-400 mt-1 block">
                                      Ordered on {lab.date || card.date}
                                    </span>
                                    {lab.resultNotes && (
                                      <p className="text-xs text-slate-600 dark:text-slate-300 mt-1 bg-slate-50 dark:bg-slate-900/40 px-2 py-1 rounded border border-slate-100 dark:border-slate-800 italic">
                                        Note: {lab.resultNotes}
                                      </p>
                                    )}
                                  </div>

                                  {hasResult ? (
                                    <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/40 flex items-center gap-1 flex-shrink-0">
                                      <CheckCircle2 size={12} className="text-emerald-600 dark:text-emerald-400" /> Result Ready
                                    </span>
                                  ) : (
                                    <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 border border-amber-200 dark:border-amber-800/40 flex items-center gap-1 flex-shrink-0">
                                      <Clock size={12} className="text-amber-600 dark:text-amber-400" /> Awaiting Results
                                    </span>
                                  )}
                                </div>

                                {/* Action Buttons */}
                                <div className="pt-2 border-t border-slate-100 dark:border-slate-700/60 flex items-center justify-between gap-2">
                                  {hasResult ? (
                                    <>
                                      <span className="text-xs text-emerald-600 dark:text-emerald-400 font-medium truncate max-w-[150px]">
                                        {lab.resultFilename || 'Document attached'}
                                      </span>
                                      <div className="flex items-center gap-2">
                                        <button
                                          type="button"
                                          onClick={() => setSelectedLabForUpload(lab)}
                                          title="Update or re-upload result document"
                                          className="p-1.5 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors"
                                        >
                                          <UploadCloud size={15} />
                                        </button>
                                        <button
                                          type="button"
                                          onClick={() => handleViewResult(lab.resultUrl)}
                                          className="flex items-center gap-1.5 px-3 py-1.5 bg-primary/10 hover:bg-primary text-primary hover:text-white rounded-lg text-xs font-bold transition-all shadow-sm"
                                        >
                                          <Eye size={13} /> View Result
                                        </button>
                                      </div>
                                    </>
                                  ) : (
                                    <>
                                      <span className="text-xs text-slate-400 italic">
                                        No file attached
                                      </span>
                                      <button
                                        type="button"
                                        onClick={() => setSelectedLabForUpload(lab)}
                                        className="flex items-center gap-1.5 px-3.5 py-1.5 bg-purple-600 hover:bg-purple-700 text-white rounded-lg text-xs font-bold transition-all shadow-sm shadow-purple-600/20"
                                      >
                                        <UploadCloud size={14} /> Upload Lab Result
                                      </button>
                                    </>
                                  )}
                                </div>

                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {/* SECTION 3: OTHER / LEGACY ORDERS */}
                    {card.legacyOrders.length > 0 && (
                      <div className="bg-slate-50 dark:bg-slate-900/30 rounded-xl border border-slate-200 dark:border-slate-700 p-4">
                        <h4 className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">
                          Additional Orders ({card.legacyOrders.length})
                        </h4>
                        <ul className="space-y-2">
                          {card.legacyOrders.map(ord => (
                            <li key={ord.id} className="text-sm font-medium text-slate-700 dark:text-slate-300 flex justify-between items-center">
                              <span>{ord.details || ord.type}</span>
                              <span className="text-xs text-slate-400">{ord.status}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
      {/* Upload Laboratory Result Modal */}
      <UploadLabModal
        isOpen={Boolean(selectedLabForUpload)}
        onClose={() => setSelectedLabForUpload(null)}
        order={selectedLabForUpload}
        onSuccess={handleLabUploadSuccess}
        uploaderRole="patient"
      />
    </div>
  );
}
