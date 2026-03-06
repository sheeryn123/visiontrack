import React, { useState } from 'react';
import { useAuthStore } from '../../stores/authStore';
import Button from '../Common/Button';

export default function RegisterForm({ onSwitchToLogin, onSuccess }) {
  const { register, loading, error, clearError } = useAuthStore();
  const [form, setForm] = useState({
    email: '',
    username: '',
    password: '',
    confirmPassword: '',
    full_name: '',
  });
  const [validationError, setValidationError] = useState('');

  const handleChange = (field) => (e) => {
    setForm((prev) => ({ ...prev, [field]: e.target.value }));
    setValidationError('');
    clearError();
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    clearError();
    setValidationError('');

    if (form.password !== form.confirmPassword) {
      setValidationError('Passwords do not match');
      return;
    }

    if (form.password.length < 8) {
      setValidationError('Password must be at least 8 characters');
      return;
    }

    try {
      await register({
        email: form.email,
        username: form.username,
        password: form.password,
        full_name: form.full_name || undefined,
      });
      if (onSuccess) onSuccess();
    } catch {
      // Error handled by store
    }
  };

  const displayError = validationError || error;

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label htmlFor="reg-email" className="block text-sm font-medium text-gray-300 mb-1.5">
          Email Address
        </label>
        <input
          id="reg-email"
          type="email"
          value={form.email}
          onChange={handleChange('email')}
          className="input-field"
          placeholder="you@example.com"
          required
        />
      </div>

      <div>
        <label htmlFor="reg-username" className="block text-sm font-medium text-gray-300 mb-1.5">
          Username
        </label>
        <input
          id="reg-username"
          type="text"
          value={form.username}
          onChange={handleChange('username')}
          className="input-field"
          placeholder="Choose a username"
          required
          minLength={3}
          pattern="[a-zA-Z0-9_-]+"
        />
      </div>

      <div>
        <label htmlFor="reg-name" className="block text-sm font-medium text-gray-300 mb-1.5">
          Full Name <span className="text-gray-600">(optional)</span>
        </label>
        <input
          id="reg-name"
          type="text"
          value={form.full_name}
          onChange={handleChange('full_name')}
          className="input-field"
          placeholder="Your full name"
        />
      </div>

      <div>
        <label htmlFor="reg-password" className="block text-sm font-medium text-gray-300 mb-1.5">
          Password
        </label>
        <input
          id="reg-password"
          type="password"
          value={form.password}
          onChange={handleChange('password')}
          className="input-field"
          placeholder="Minimum 8 characters"
          required
          minLength={8}
        />
      </div>

      <div>
        <label htmlFor="reg-confirm" className="block text-sm font-medium text-gray-300 mb-1.5">
          Confirm Password
        </label>
        <input
          id="reg-confirm"
          type="password"
          value={form.confirmPassword}
          onChange={handleChange('confirmPassword')}
          className="input-field"
          placeholder="Re-enter your password"
          required
        />
      </div>

      {displayError && (
        <div className="rounded-lg bg-red-900/30 border border-red-800 px-4 py-3 text-sm text-red-400">
          {displayError}
        </div>
      )}

      <Button type="submit" className="w-full" loading={loading}>
        Create Account
      </Button>

      <p className="text-center text-sm text-gray-500">
        Already have an account?{' '}
        <button
          type="button"
          onClick={onSwitchToLogin}
          className="text-primary-400 hover:text-primary-300 font-medium"
        >
          Sign in
        </button>
      </p>
    </form>
  );
}
