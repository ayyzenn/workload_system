import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { unwrap } from '@/services/http'

export type LoginResult = {
  success: boolean
}

export const authApi = {
  /** Check the sign-in against FWMS_LOGIN_USERNAME / FWMS_LOGIN_PASSWORD on the server. */
  login(username: string, password: string): Promise<LoginResult> {
    return unwrap(
      apiClient.post<LoginResult>(`${API_PREFIX}/auth/login`, { username, password }),
    )
  },
}
