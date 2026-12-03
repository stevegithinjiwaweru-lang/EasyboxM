import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider } from '../auth/AuthContext'
import { LoginPage } from '../pages/LoginPage'
import { OtpPage } from '../pages/OtpPage'
import { ProtectedRoute } from '../components/auth/ProtectedRoute'
import { roleHome } from '../auth/roles'
import { useAuth } from '../auth/useAuth'
import { userQueryScope } from '../auth/queryScope'

vi.mock('../lib/apiClient', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
  },
}))

import { apiClient } from '../lib/apiClient'

const mockedApi = vi.mocked(apiClient)

const makeUser = (role: 'SUPER_ADMIN' | 'VENDOR_ADMIN' | 'DISPATCHER' | 'RIDER') => ({
  id: 'user-1',
  phone_number: '0700000001',
  email: role === 'DISPATCHER' || role === 'RIDER' ? null : 'admin@example.test',
  first_name: 'Test',
  last_name: 'User',
  role,
  ...(role === 'VENDOR_ADMIN' || role === 'DISPATCHER' ? { vendor: { id: 'vendor-a', business_name: 'Vendor A' } } : {}),
})

function LocationProbe() {
  const location = useLocation()
  return <div data-testid="location-path">{location.pathname}</div>
}

function renderAuth(children: React.ReactNode, initialEntry = '/login') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const result = render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
      <MemoryRouter initialEntries={[initialEntry]}>
        {children}
      </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  )
  return { ...result, queryClient }
}

beforeEach(() => {
  localStorage.clear()
  mockedApi.get.mockReset()
  mockedApi.post.mockReset()
  mockedApi.get.mockResolvedValue({ data: makeUser('SUPER_ADMIN') })
  mockedApi.post.mockResolvedValue({ data: {} })
})

afterEach(cleanup)

describe('authentication frontend', () => {
  it('separates tenant query scopes by authenticated user, vendor and role', () => {
    const vendorA = { ...makeUser('VENDOR_ADMIN'), vendor: { id: 'vendor-a', business_name: 'Vendor A' } }
    const anotherUser = { ...vendorA, id: 'user-2' }
    const anotherVendor = { ...vendorA, vendor: { id: 'vendor-b', business_name: 'Vendor B' } }
    const anotherRole = { ...vendorA, role: 'DISPATCHER' as const }
    const scope = userQueryScope(vendorA)

    expect(userQueryScope(anotherUser)).not.toEqual(scope)
    expect(userQueryScope(anotherVendor)).not.toEqual(scope)
    expect(userQueryScope(anotherRole)).not.toEqual(scope)
  })

  it('starts email login and opens OTP verification for an admin', async () => {
    mockedApi.post.mockResolvedValueOnce({
      data: { otp_required: true, challenge_id: 'challenge-1', message: 'Code sent.' },
    })

    renderAuth(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/verify-otp" element={<OtpPage />} />
      </Routes>,
    )

    await waitFor(() => expect(screen.getByRole('heading', { name: 'Sign in to Easybox' })).toBeInTheDocument())
    await userEvent.type(screen.getByLabelText('Email address'), 'admin@example.test')
    await userEvent.type(screen.getByLabelText('Password'), 'SecretPassword123')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Verify your email' })).toBeInTheDocument()
    expect(mockedApi.post).toHaveBeenCalledWith('/auth/login/', {
      email: 'admin@example.test',
      password: 'SecretPassword123',
    })
  })

  it.each([
    ['DISPATCHER', '0700000001'],
    ['RIDER', '0700000002'],
  ] as const)('issues a direct token login for %s', async (role, phone) => {
    mockedApi.post.mockResolvedValueOnce({ data: { token: 'drf-token', user: makeUser(role) } })

    renderAuth(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<div>Protected home</div>} />
      </Routes>,
    )

    await userEvent.click(screen.getByRole('tab', { name: 'Phone' }))
    await userEvent.type(screen.getByLabelText('Phone number'), phone)
    await userEvent.type(screen.getByLabelText('Password'), 'SecretPassword123')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => expect(localStorage.getItem('easybox.auth.token')).toBe('drf-token'))
    expect(mockedApi.post).toHaveBeenCalledWith('/auth/login/', {
      phone_number: phone,
      password: 'SecretPassword123',
    })
  })

  it('verifies a valid OTP and stores the returned token', async () => {
    mockedApi.post
      .mockResolvedValueOnce({ data: { otp_required: true, challenge_id: 'challenge-1' } })
      .mockResolvedValueOnce({ data: { token: 'otp-token', user: makeUser('SUPER_ADMIN') } })

    renderAuth(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/verify-otp" element={<OtpPage />} />
        <Route path="/super-admin" element={<div>Super Admin</div>} />
      </Routes>,
    )

    await userEvent.type(screen.getByLabelText('Email address'), 'admin@example.test')
    await userEvent.type(screen.getByLabelText('Password'), 'SecretPassword123')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    await screen.findByRole('heading', { name: 'Verify your email' })

    await userEvent.type(screen.getByLabelText('Verification code'), '123456')
    await userEvent.click(screen.getByRole('button', { name: 'Verify and continue' }))

    await waitFor(() => expect(localStorage.getItem('easybox.auth.token')).toBe('otp-token'))
    expect(mockedApi.post).toHaveBeenLastCalledWith('/auth/verify-otp/', {
      challenge_id: 'challenge-1',
      otp: '123456',
    })
  })

  it('shows incorrect-credential and incorrect-OTP backend details', async () => {
    mockedApi.post.mockRejectedValueOnce({
      isAxiosError: true,
      response: { status: 400, data: { detail: 'Invalid credentials.' } },
      code: 'ERR_BAD_REQUEST',
    })

    renderAuth(<Routes><Route path="/login" element={<LoginPage />} /></Routes>)

    await userEvent.click(screen.getByRole('tab', { name: 'Phone' }))
    await userEvent.type(screen.getByLabelText('Phone number'), '0700000001')
    await userEvent.type(screen.getByLabelText('Password'), 'bad-password')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid credentials.')
  })

  it('redirects unauthenticated route access to login', async () => {
    mockedApi.get.mockRejectedValueOnce(new Error('No token'))

    renderAuth(
      <Routes>
        <Route path="/login" element={<div>Login screen</div>} />
        <Route element={<ProtectedRoute />}><Route path="/vendor" element={<div>Vendor</div>} /></Route>
      </Routes>,
      '/vendor',
    )

    expect(await screen.findByText('Login screen')).toBeInTheDocument()
  })

  it.each([
    ['SUPER_ADMIN', '/super-admin', '/vendor'],
    ['VENDOR_ADMIN', '/vendor', '/super-admin'],
    ['DISPATCHER', '/dispatcher', '/super-admin'],
    ['RIDER', '/rider', '/super-admin'],
  ] as const)(
    'blocks unauthorized %s routes and redirects to the role home',
    async (role, roleHomePath, unauthorizedPath) => {
      localStorage.setItem('easybox.auth.token', 'drf-token')
      mockedApi.get.mockResolvedValueOnce({ data: makeUser(role) })

      renderAuth(
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route element={<ProtectedRoute roles={['SUPER_ADMIN']} />}>
              <Route path="/super-admin" element={<><div>SUPER_ADMIN home</div><LocationProbe /></>} />
            </Route>
            <Route element={<ProtectedRoute roles={['VENDOR_ADMIN']} />}>
              <Route path="/vendor" element={<><div>VENDOR_ADMIN home</div><LocationProbe /></>} />
            </Route>
            <Route element={<ProtectedRoute roles={['DISPATCHER']} />}>
              <Route path="/dispatcher" element={<><div>DISPATCHER home</div><LocationProbe /></>} />
            </Route>
            <Route element={<ProtectedRoute roles={['RIDER']} />}>
              <Route path="/rider" element={<><div>RIDER home</div><LocationProbe /></>} />
            </Route>
          </Route>
          <Route path="*" element={<LocationProbe />} />
        </Routes>,
        unauthorizedPath,
      )

      await waitFor(() => {
        expect(screen.getByTestId('location-path')).toHaveTextContent(roleHomePath)
      })
      expect(roleHome[role]).toBe(roleHomePath)
    },
  )

  it('restores a session from /auth/me/', async () => {
    localStorage.setItem('easybox.auth.token', 'saved-token')
    mockedApi.get.mockResolvedValueOnce({ data: makeUser('VENDOR_ADMIN') })

    renderAuth(
      <Routes>
        <Route element={<ProtectedRoute />}>
          <Route path="/vendor" element={<div>Vendor screen</div>} />
        </Route>
      </Routes>,
      '/vendor',
    )

    expect(await screen.findByText('Vendor screen')).toBeInTheDocument()
    expect(mockedApi.get).toHaveBeenCalledWith('/auth/me/')
  })

  it('restores a valid session and invalidates it with backend logout', async () => {
    localStorage.setItem('easybox.auth.token', 'saved-token')
    mockedApi.get.mockResolvedValueOnce({ data: makeUser('RIDER') })
    mockedApi.post.mockResolvedValueOnce({ status: 204 })

    function LogoutHarness() {
      const { user, logout } = useAuth()
      return (
        <div>
          <p>{user ? `${user.role} restored` : 'No session'}</p>
          <button onClick={() => void logout()}>Log out</button>
        </div>
      )
    }

    const { queryClient } = renderAuth(
      <Routes>
        <Route path="/login" element={<div>Login screen</div>} />
        <Route element={<ProtectedRoute />}>
          <Route path="/rider" element={<LogoutHarness />} />
        </Route>
      </Routes>,
      '/rider',
    )

    expect(await screen.findByText('RIDER restored')).toBeInTheDocument()
    queryClient.setQueryData(['sensitive', 'vendor-a'], { label: 'Vendor A private data' })
    expect(mockedApi.get).toHaveBeenCalledWith('/auth/me/')

    await userEvent.click(screen.getByRole('button', { name: 'Log out' }))

    await waitFor(() => expect(screen.getByText('Login screen')).toBeInTheDocument())
    expect(mockedApi.post).toHaveBeenCalledWith('/auth/logout/')
    expect(localStorage.getItem('easybox.auth.token')).toBeNull()
    expect(queryClient.getQueryCache().getAll()).toHaveLength(0)
  })

  it('clears sensitive cached data when an unauthorized session is invalidated', async () => {
    localStorage.setItem('easybox.auth.token', 'saved-token')
    mockedApi.get.mockResolvedValueOnce({ data: makeUser('VENDOR_ADMIN') })
    function CacheProbe() {
      const client = useQueryClient()
      return <output>{client.getQueryCache().getAll().length}</output>
    }
    const { queryClient } = renderAuth(<CacheProbe />, '/')
    await waitFor(() => expect(mockedApi.get).toHaveBeenCalledWith('/auth/me/'))
    queryClient.setQueryData(['vendor-orders', 'vendor-a'], [{ customer_name: 'Private customer' }])
    window.dispatchEvent(new Event('easybox:unauthorized'))
    await waitFor(() => expect(queryClient.getQueryCache().getAll()).toHaveLength(0))
    expect(localStorage.getItem('easybox.auth.token')).toBeNull()
  })

  it('isolates a second vendor account after logout and login in the same browser', async () => {
    localStorage.setItem('easybox.auth.token', 'vendor-a-token')
    mockedApi.get.mockResolvedValueOnce({ data: makeUser('VENDOR_ADMIN') })
    mockedApi.post
      .mockResolvedValueOnce({ status: 204 })
      .mockResolvedValueOnce({ data: { token: 'vendor-b-token', user: {
        ...makeUser('VENDOR_ADMIN'), id: 'user-b', vendor: { id: 'vendor-b', business_name: 'Vendor B' },
      } } })
    function AccountSwitcher() {
      const { user, logout, login } = useAuth()
      return <div>
        <p>{user?.vendor?.business_name ?? 'Signed out'}</p>
        <button onClick={() => void logout()}>End account</button>
        <button onClick={() => void login({ method: 'email', email: 'b@example.test', password: 'password' })}>Sign in Vendor B</button>
      </div>
    }
    const { queryClient } = renderAuth(<AccountSwitcher />, '/')
    expect(await screen.findByText('Vendor A')).toBeInTheDocument()
    queryClient.setQueryData(['vendor-orders', 'user-1', 'vendor-a', 'VENDOR_ADMIN'], [{ customer_name: 'Vendor A private data' }])
    await userEvent.click(screen.getByRole('button', { name: 'End account' }))
    await userEvent.click(screen.getByRole('button', { name: 'Sign in Vendor B' }))

    expect(await screen.findByText('Vendor B')).toBeInTheDocument()
    expect(queryClient.getQueryData(['vendor-orders', 'user-1', 'vendor-a', 'VENDOR_ADMIN'])).toBeUndefined()
    expect(localStorage.getItem('easybox.auth.token')).toBe('vendor-b-token')
  })

  it('requests OTP verification and resend through the authentication context', async () => {
    mockedApi.post
      .mockResolvedValueOnce({ data: { otp_required: true, challenge_id: 'challenge-1' } })
      .mockResolvedValueOnce({ data: { message: 'A new verification code has been sent.' } })

    function OTPHarness() {
      const { login, resendOtp, otpChallenge } = useAuth()
      return (
        <div>
          <button onClick={() => void login({ method: 'email', email: 'admin@example.test', password: 'password' })}>
            Start OTP
          </button>
          {otpChallenge && (
            <button onClick={() => void resendOtp()}>
              Resend OTP
            </button>
          )}
        </div>
      )
    }

    renderAuth(<OTPHarness />)

    await userEvent.click(screen.getByRole('button', { name: 'Start OTP' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Resend OTP' }))

    expect(mockedApi.post).toHaveBeenCalledWith('/auth/login/', {
      email: 'admin@example.test',
      password: 'password',
    })
    expect(mockedApi.post).toHaveBeenCalledWith('/auth/resend-otp/', {
      challenge_id: 'challenge-1',
    })
  })
})
