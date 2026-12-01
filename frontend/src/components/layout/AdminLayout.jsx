import DashboardLayout from './DashboardLayout';
import { ROLES } from '../../utils/constants';

const AdminLayout = () => <DashboardLayout navRole={ROLES.ADMIN} />;

export default AdminLayout;
