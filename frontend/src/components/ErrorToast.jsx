import { AlertCircle } from "lucide-react";

export const ErrorToast = ({ message, onClose }) => (
  <div className="fixed top-4 right-4 bg-red-900/90 border border-red-500 rounded-lg p-4 max-w-md shadow-lg z-50">
    <div className="flex items-start gap-3">
      <AlertCircle className="text-red-500 flex-shrink-0" size={20} />
      <div className="flex-1">
        <p className="text-white text-sm">{message}</p>
      </div>
      <button onClick={onClose} className="text-gray-400 hover:text-white">×</button>
    </div>
  </div>
);