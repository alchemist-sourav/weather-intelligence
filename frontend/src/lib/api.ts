import {
  WeatherRecord,
  WeatherListResponse,
  WeatherSearchRequest,
  APIError,
} from "@/types/weather"

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001"

export class ApiError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(message: string, status: number, body: unknown) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.body = body
  }
}

class ApiClient {
  private baseURL: string

  constructor(baseURL: string) {
    this.baseURL = baseURL
  }

  /**
   * Robust response handler.
   * - Never parses a body from 204/205 No Content responses.
   * - Parses JSON only when the Content-Type indicates JSON and the body is non-empty.
   * - Reads non-JSON bodies as text for diagnostics instead of throwing on JSON.parse.
   * - Throws ApiError for non-ok responses, preserving status and backend detail.
   */
  private async parseResponse<T>(response: Response): Promise<T> {
    const status = response.status

    // 204 No Content / 205 Reset Content have no body to parse.
    if (status === 204 || status === 205) {
      return null as unknown as T
    }

    const contentType = response.headers.get("content-type") || ""
    const isJson = contentType.includes("application/json")

    let body: unknown
    if (isJson) {
      const text = await response.text().catch(() => "")
      if (!text.trim()) {
        body = null
      } else {
        try {
          body = JSON.parse(text)
        } catch {
          // Body claimed to be JSON but isn't. Treat as empty rather than crashing.
          body = null
        }
      }
    } else {
      // Non-JSON error response (e.g. HTML error page). Capture text for diagnostics.
      body = await response.text().catch(() => "")
    }

    if (!response.ok) {
      let message: string
      if (isJson && body !== null && typeof body === "object" && "detail" in body) {
        message = String((body as { detail: unknown }).detail)
      } else if (typeof body === "string" && body.trim()) {
        message = body.trim().slice(0, 300)
      } else {
        message = `Request failed with status ${status}`
      }
      throw new ApiError(message, status, body)
    }

    return body as T
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const url = `${this.baseURL}${endpoint}`
    const response = await fetch(url, {
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
      ...options,
    })

    return this.parseResponse<T>(response)
  }

  async searchWeather(city: string): Promise<WeatherRecord> {
    return this.request<WeatherRecord>("/api/v1/weather/search", {
      method: "POST",
      body: JSON.stringify({ city }),
    })
  }

  async listWeatherRecords(
    page: number = 1,
    perPage: number = 10,
    city?: string
  ): Promise<WeatherListResponse> {
    const params = new URLSearchParams({
      page: page.toString(),
      per_page: perPage.toString(),
    })
    if (city) {
      params.append("city", city)
    }
    return this.request<WeatherListResponse>(`/api/v1/weather/?${params}`)
  }

  async getWeatherRecord(id: number): Promise<WeatherRecord> {
    return this.request<WeatherRecord>(`/api/v1/weather/${id}`)
  }

  async deleteWeatherRecord(id: number): Promise<void> {
    // DELETE returns 204 No Content; parseResponse returns null without parsing a body.
    await this.request<void>(`/api/v1/weather/${id}`, {
      method: "DELETE",
    })
  }

  async healthCheck(): Promise<{ status: string }> {
    return this.request<{ status: string }>("/health")
  }
}

export const api = new ApiClient(API_URL)
