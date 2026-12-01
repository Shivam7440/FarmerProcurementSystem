import { Link } from 'react-router-dom';
import { Compass } from 'lucide-react';
import Button from '../components/common/Button';

const NotFound = () => (
  <div className="flex min-h-screen flex-col items-center justify-center bg-cream p-6 text-center">
    <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-forest text-lime">
      <Compass className="h-8 w-8" />
    </div>
    <h1 className="text-3xl font-bold text-ink">Page Not Found</h1>
    <p className="mt-2 max-w-md text-base text-muted">
      The page you are looking for does not exist or has been moved.
    </p>
    <Link to="/login" className="mt-6">
      <Button>Return Home</Button>
    </Link>
  </div>
);

export default NotFound;
