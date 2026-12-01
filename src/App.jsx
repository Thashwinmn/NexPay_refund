import React, { useEffect, useState } from 'react';
import Navbar from './components/Navbar';
import Dashboard from './components/Dashboard';
import Toast from './components/Toast';
import RbiModal from './components/RbiModal';
import { ShieldCheck, Scale, ExternalLink, Heart } from 'lucide-react';
import { testSupabaseConnection } from './lib/supabaseClient';
import './styles/index.css';
import './styles/dashboard.css';

export default function App() {
  const [toast, setToast] = useState(null);
  const [isRbiModalOpen, setIsRbiModalOpen] = useState(false);

  useEffect(() => {
    testSupabaseConnection().catch(() => {});
  }, []);

  const showToast = (toastData) => {
    setToast(toastData);
  };

  const closeToast = () => {
    setToast(null);
  };

  return (
    <div className="nexpay-app-wrapper">
      {/* Toast Notification Provider */}
      <Toast toast={toast} onClose={closeToast} />

      {/* Top Fintech Navigation Bar */}
      <Navbar onOpenRbiModal={() => setIsRbiModalOpen(true)} />

      {/* Main Bank Complaint Dashboard */}
      <Dashboard onShowToast={showToast} />

      {/* Footer */}
      <footer className="nexpay-footer">
        <div className="footer-container">
          <div className="footer-top-row">
            <div className="footer-brand-meta">
              <div className="footer-logo">
                <span className="footer-logo-n">N</span>
                <span className="footer-logo-text">NEX PAY</span>
              </div>
              <p className="footer-text">
                Empowering Indian consumers to swiftly resolve failed UPI transactions and claim legitimate regulatory compensation.
              </p>
            </div>

            <div className="footer-compliance-badges">
              <div className="footer-pill">
                <ShieldCheck size={14} className="text-emerald" />
                <span>Verified Bank Redressal Channels</span>
              </div>
              <div className="footer-pill">
                <Scale size={14} className="text-purple" />
                <span>RBI DPSS.CO.PD Circular Compliant</span>
              </div>
            </div>
          </div>

          <div className="footer-divider"></div>

          <div className="footer-bottom-row">
            <p className="footer-disclaimer">
              <strong>Disclaimer:</strong> NEX PAY is an independent dispute assistance utility. We do not transmit funds, solicit banking PINs/OTPs, or send emails automatically without user review. All contact details are verified against official portals of SBI, HDFC Bank, and ICICI Bank.
            </p>
            <div className="footer-copy">
              © {new Date().getFullYear()} NEX PAY • Bank Complaint Assistance Platform
            </div>
          </div>
        </div>
      </footer>

      {/* Global RBI Mandates Modal */}
      <RbiModal
        isOpen={isRbiModalOpen}
        onClose={() => setIsRbiModalOpen(false)}
      />
    </div>
  );
}
