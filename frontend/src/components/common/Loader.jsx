import { Loader2 } from 'lucide-react';

const Loader = ({ message = 'Loading...', fullPage = true }) => (
  <div
    className={`flex flex-col items-center justify-center gap-3 text-muted ${
      fullPage ? 'min-h-[60vh]' : 'py-10'
    }`}
  >
    <Loader2 className="h-8 w-8 animate-spin text-forest" aria-hidden="true" />
    <span className="text-sm font-medium">{message}</span>
  </div>
);

export default Loader;
