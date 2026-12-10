export interface WeatherRecord {
  id: number
  city: string
  country: string
  latitude: number
  longitude: number
  temperature: number
  feels_like: number
  humidity: number
  wind_speed: number
  weather_code: number
  weather_description: string
  pressure?: number | null
  air_quality?: string | null
  raw_api_response?: Record<string, unknown> | null
  created_at: string
  updated_at: string
}

export interface WeatherSearchRequest {
  city: string
}

export interface WeatherListResponse {
  items: WeatherRecord[]
  total: number
  page: number
  per_page: number
  total_pages: number
}

export interface APIError {
  detail: string
}

export interface GeocodeResult {
  name: string
  latitude: number
  longitude: number
  country: string
  region: string
  city: string
}

export interface WeatherSearchResponse extends WeatherRecord {}