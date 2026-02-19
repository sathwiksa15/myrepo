export const SuccessToast = ({ message, onClose }) => (
  <div className="fixed top-4 right-4 bg-green-900/90 border border-green-500 rounded-lg p-4 max-w-md shadow-lg z-50">
    <div className="flex items-start gap-3">
      <div className="text-green-500">✓</div>
      <div className="flex-1">
        <p className="text-white text-sm">{message}</p>
      </div>
      <button onClick={onClose} className="text-gray-400 hover:text-white">×</button>
    </div>
  </div>
);