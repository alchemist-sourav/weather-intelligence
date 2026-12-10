import { WeatherRecord, WeatherListResponse, WeatherSearchRequest, APIError } from "@/types/weather"

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001"

class ApiClient {
  private baseURL: string

  constructor(baseURL: string) {
    this.baseURL = baseURL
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

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({ detail: "Unknown error" }))
      throw new Error(errorBody.detail || `Request failed with status ${response.status}`)
    }

    return response.json()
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
    await this.request(`/api/v1/weather/${id}`, {
      method: "DELETE",
    })
  }

  async healthCheck(): Promise<{ status: string }> {
    return this.request<{ status: string }>("/health")
  }
}

export const api = new ApiClient(API_URL)