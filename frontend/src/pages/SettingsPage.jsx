import React, { useState, useEffect } from 'react';
import { useAuthStore } from '../stores/authStore';
import { authAPI } from '../api/auth';
import Button from '../components/Common/Button';

export default function SettingsPage() {
  const { user, fetchProfile } = useAuthStore();
  const [profile, setProfile] = useState({ full_name: '', email: '' });
  const [passwords, setPasswords] = useState({ current: '', new: '', confirm: '' });
  const [profileMsg, setProfileMsg] = useState('');
  const [passwordMsg, setPasswordMsg] = useState('');
  const [profileLoading, setProfileLoading] = useState(false);
  const [passwordLoading, setPasswordLoading] = useState(false);

  useEffect(() => {
    if (user) {
      setProfile({ full_name: user.full_name || '', email: user.email || '' });
    }
  }, [user]);

  const handleProfileUpdate = async (e) => {
    e.preventDefault();
    setProfileLoading(true);
    setProfileMsg('');
    try {
      await authAPI.updateProfile(profile);
      await fetchProfile();
      setProfileMsg('Profile updated successfully');
    } catch (err) {
      setProfileMsg(err.response?.data?.detail || 'Failed to update profile');
    } finally {
      setProfileLoading(false);
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setPasswordMsg('');

    if (passwords.new !== passwords.confirm) {
      setPasswordMsg('New passwords do not match');
      return;
    }
    if (passwords.new.length < 8) {
      setPasswordMsg('Password must be at least 8 characters');
      return;
    }

    setPasswordLoading(true);
    try {
      await authAPI.changePassword(passwords.current, passwords.new);
      setPasswords({ current: '', new: '', confirm: '' });
      setPasswordMsg('Password changed successfully');
    } catch (err) {
      setPasswordMsg(err.response?.data?.detail || 'Failed to change password');
    } finally {
      setPasswordLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="text-2xl font-bold text-gray-100">Settings</h1>
        <p className="text-sm text-gray-500 mt-1">Manage your account and preferences</p>
      </div>

      {/* Profile section */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-100 mb-4">Profile</h2>
        <form onSubmit={handleProfileUpdate} className="space-y-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">Username</label>
            <input type="text" value={user?.username || ''} disabled
              className="input-field opacity-60 cursor-not-allowed" />
            <p className="text-xs text-gray-600 mt-1">Username cannot be changed</p>
          </div>

          <div>
            <label className="block text-sm text-gray-400 mb-1">Email</label>
            <input type="email" value={profile.email}
              onChange={(e) => setProfile({ ...profile, email: e.target.value })}
              className="input-field" />
          </div>

          <div>
            <label className="block text-sm text-gray-400 mb-1">Full Name</label>
            <input type="text" value={profile.full_name}
              onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
              className="input-field" placeholder="Your full name" />
          </div>

          {profileMsg && (
            <p className={`text-sm ${profileMsg.includes('success') ? 'text-green-400' : 'text-red-400'}`}>
              {profileMsg}
            </p>
          )}

          <Button type="submit" loading={profileLoading}>Save Profile</Button>
        </form>
      </div>

      {/* Password section */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-100 mb-4">Change Password</h2>
        <form onSubmit={handlePasswordChange} className="space-y-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">Current Password</label>
            <input type="password" value={passwords.current}
              onChange={(e) => setPasswords({ ...passwords, current: e.target.value })}
              className="input-field" required />
          </div>

          <div>
            <label className="block text-sm text-gray-400 mb-1">New Password</label>
            <input type="password" value={passwords.new}
              onChange={(e) => setPasswords({ ...passwords, new: e.target.value })}
              className="input-field" required minLength={8} />
          </div>

          <div>
            <label className="block text-sm text-gray-400 mb-1">Confirm New Password</label>
            <input type="password" value={passwords.confirm}
              onChange={(e) => setPasswords({ ...passwords, confirm: e.target.value })}
              className="input-field" required />
          </div>

          {passwordMsg && (
            <p className={`text-sm ${passwordMsg.includes('success') ? 'text-green-400' : 'text-red-400'}`}>
              {passwordMsg}
            </p>
          )}

          <Button type="submit" loading={passwordLoading}>Change Password</Button>
        </form>
      </div>

      {/* System info */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-100 mb-4">System Information</h2>
        <div className="space-y-2 text-sm">
          <div className="flex justify-between">
            <span className="text-gray-500">Version</span>
            <span className="text-gray-300">1.0.0</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">API Endpoint</span>
            <span className="text-gray-300 font-mono text-xs">{import.meta.env.VITE_API_URL || 'localhost:8000'}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">Account Type</span>
            <span className="text-gray-300">{user?.is_superuser ? 'Administrator' : 'Standard'}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">Account Created</span>
            <span className="text-gray-300">
              {user?.created_at ? new Date(user.created_at).toLocaleDateString() : 'N/A'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
