import { useAuth } from '../../context/AuthContext';
export default function AccountAvatar({ children }) {
  const { userProfile } = useAuth();
  const image = userProfile?.photoDataUrl;
  return typeof image === 'string' && /^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(image)
    ? <img src={image} alt="Profile photo" className="h-full w-full rounded-full object-cover" /> : children;
}
