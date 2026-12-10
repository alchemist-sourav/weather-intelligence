"use client"

import { useState, useEffect, useCallback } from "react"
import { Search, Cloud, Sun, Wind, Droplet, Trash2, RefreshCw, AlertCircle, CheckCircle } from "lucide-react"
import { api, ApiError } from "@/lib/api"
import {
  WeatherRecord,
  WeatherListResponse,
  APIError,
} from "@/types/weather"

const WEATHER_CODE_DESCRIPTIONS: Record<number, string> = {
  0: "Clear sky",
  1: "Mainly clear",
  2: "Partly cloudy",
  3: "Overcast",
  45: "Fog",
  48: "Fog",
  51: "Light drizzle",
  53: "Moderate drizzle",
  55: "Dense drizzle",
  61: "Slight rain",
  63: "Moderate rain",
  65: "Heavy rain",
  66: "Light freezing rain",
  67: "Heavy freezing rain",
  71: "Light snow fall",
  73: "Moderate snow fall",
  75: "Heavy snow fall",
  77: "Snow grains",
  80: "Slight rain showers",
  81: "Moderate rain showers",
  82: "Violent rain showers",
  85: "Slight snow showers",
  86: "Heavy snow showers",
  95: "Thunderstorm",
  96: "Thunderstorm with slight hail",
  99: "Thunderstorm with heavy hail",
}

const WEATHER_ICONS: Record<number, React.ElementType> = {
  0: Sun,
  1: Sun,
  2: Cloud,
  3: Cloud,
  45: Cloud,
  48: Cloud,
  51: Cloud,
  53: Cloud,
  55: Cloud,
  61: Cloud,
  63: Cloud,
  65: Cloud,
  66: Cloud,
  67: Cloud,
  71: Cloud,
  73: Cloud,
  75: Cloud,
  77: Cloud,
  80: Cloud,
  81: Cloud,
  82: Cloud,
  85: Cloud,
  86: Cloud,
  95: Cloud,
  96: Cloud,
  99: Cloud,
}

function getWeatherIcon(code: number): React.ElementType {
  return WEATHER_ICONS[code] || Cloud
}

function getWeatherDescription(code: number): string {
  return WEATHER_CODE_DESCRIPTIONS[code] || "Unknown"
}

function HistoryIcon() {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 4.05" />
      <path d="M7 10v3c0 3.31 3.691 4 5 4 1.31 0 2.53-.54 3.41-1.43" />
      <path d="M17 14c-1.31 0-2.53-.54-3.41-1.43" />
    </svg>
  )
}

export default function Home() {
  const [searchQuery, setSearchQuery] = useState("")
  const [currentWeather, setCurrentWeather] = useState<WeatherRecord | null>(null)
  const [history, setHistory] = useState<WeatherRecord[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [historyLoading, setHistoryLoading] = useState(false)

  const fetchHistory = useCallback(async () => {
    setHistoryLoading(true)
    try {
      const response: WeatherListResponse = await api.listWeatherRecords(1, 20)
      setHistory(response.items)
    } catch (err) {
      console.error("Failed to fetch history:", err)
    } finally {
      setHistoryLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchHistory()
  }, [fetchHistory])

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!searchQuery.trim()) return

    setLoading(true)
    setError(null)
    setSuccess(null)

    try {
      const weather = await api.searchWeather(searchQuery.trim())
      setCurrentWeather(weather)
      setSuccess(`Weather data retrieved for ${weather.city}`)
      setHistory([weather, ...history.filter((h) => h.id !== weather.id)])
    } catch (err) {
      const apiError = err as ApiError
      const status = apiError.status ? ` (${apiError.status})` : ""
      setError(`${apiError.message || "Failed to retrieve weather data"}${status}`)
      setCurrentWeather(null)
    } finally {
      setLoading(false)
    }
  }

  const handleSelectHistory = (record: WeatherRecord) => {
    setCurrentWeather(record)
    setError(null)
    setSuccess(null)
  }

  const handleDelete = async (id: number) => {
    if (!window.confirm("Are you sure you want to delete this record?")) return
    try {
      await api.deleteWeatherRecord(id)
      setHistory(history.filter((h) => h.id !== id))
      if (currentWeather?.id === id) {
        setCurrentWeather(null)
      }
      setSuccess("Record deleted successfully")
    } catch (err) {
      const apiError = err as ApiError
      const status = apiError.status ? ` (${apiError.status})` : ""
      setError(`${apiError.message || "Failed to delete record"}${status}`)
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between h-16">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
                <Cloud className="w-5 h-5 text-white" />
              </div>
              <h1 className="text-xl font-bold text-gray-900">Weather Intelligence</h1>
            </div>
            <div className="flex items-center gap-4">
              <button
                onClick={fetchHistory}
                disabled={historyLoading}
                className="flex items-center gap-2 px-3 py-2 text-sm font-medium text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
              >
                <RefreshCw className="w-4 h-4" />
                {historyLoading ? "Loading..." : "Refresh History"}
              </button>
            </div>
          </div>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {success && (
          <div className="mb-6 p-4 bg-green-50 border border-green-200 rounded-lg flex items-center gap-3">
            <CheckCircle className="w-5 h-5 text-green-600" />
            <span className="text-sm text-green-800">{success}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          <div className="lg:col-span-8">
            <section className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-6">
              <h2 className="text-2xl font-bold text-gray-900 mb-6">Search Weather</h2>
              <form onSubmit={handleSearch} className="max-w-md">
                <div className="flex flex-col sm:flex-row gap-3">
                  <div className="flex-1">
                    <label htmlFor="city" className="block text-sm font-medium text-gray-700 mb-2">
                      Enter city name
                    </label>
                    <input
                      id="city"
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="e.g. London, Tokyo, New York"
                      className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all"
                      disabled={loading}
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={loading || !searchQuery.trim()}
                    className="px-6 py-3 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-all flex items-center gap-2"
                  >
                    {loading ? (
                      <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                    ) : (
                      <Search className="w-4 h-4" />
                    )}
                    {loading ? "Searching..." : "Search"}
                  </button>
                </div>
                {searchQuery.trim() && !loading && !error && !currentWeather && (
                  <p className="mt-2 text-sm text-gray-500">Press Enter or click Search to get weather data</p>
                )}
              </form>
            </section>

            {error && (
              <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg flex items-center gap-3">
                <AlertCircle className="w-5 h-5 text-red-600" />
                <div>
                  <h3 className="font-medium text-red-800">Error</h3>
                  <p className="text-sm text-red-700">{error}</p>
                </div>
              </div>
            )}

            {currentWeather && (
              <section className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
                <h2 className="text-2xl font-bold text-gray-900 mb-6">Current Weather</h2>
                <div className="flex flex-col lg:flex-row gap-8 items-center">
                  <div className="flex-1 text-center lg:text-left">
                    <div className="flex flex-col lg:flex-row items-center lg:items-start gap-4 mb-6">
                      <div className="w-16 h-16 bg-gray-100 rounded-xl flex items-center justify-center">
                        <WeatherIcon code={currentWeather.weather_code} />
                      </div>
                      <div>
                        <h1 className="text-4xl font-bold text-gray-900">
                          {currentWeather.city}, {currentWeather.country}
                        </h1>
                        <p className="text-gray-500 capitalize">
                          {getWeatherDescription(currentWeather.weather_code)}
                        </p>
                      </div>
                    </div>
                    <div className="text-6xl font-bold text-gray-900">
                      {currentWeather.temperature}°C
                    </div>
                    <div className="mt-2 text-gray-600">
                      Feels like {currentWeather.feels_like}°C
                    </div>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-8 lg:mt-0 lg:col-span-2 lg:h-full">
                    <div className="bg-gray-50 rounded-lg p-4 text-center">
                      <div className="text-gray-500 text-xs uppercase font-semibold tracking-wider">Humidity</div>
                      <div className="text-2xl font-bold text-gray-900">{currentWeather.humidity}%</div>
                    </div>
                    <div className="bg-gray-50 rounded-lg p-4 text-center">
                      <div className="text-gray-500 text-xs uppercase font-semibold tracking-wider">Wind</div>
                      <div className="text-2xl font-bold text-gray-900">
                        {currentWeather.wind_speed} km/h
                      </div>
                    </div>
                    <div className="bg-gray-50 rounded-lg p-4 text-center">
                      <div className="text-gray-500 text-xs uppercase font-semibold tracking-wider">Pressure</div>
                      <div className="text-2xl font-bold text-gray-900">
                        {currentWeather.pressure ? currentWeather.pressure + " hPa" : "N/A"}
                      </div>
                    </div>
                    <div className="bg-gray-50 rounded-lg p-4 text-center">
                      <div className="text-gray-500 text-xs uppercase font-semibold tracking-wider">Updated</div>
                      <div className="text-2xl font-bold text-gray-900">
                        {new Date(currentWeather.updated_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </div>
                    </div>
                  </div>
                </div>
              </section>
            )}
          </div>

          <div className="lg:col-span-4">
            <section className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
              <div className="flex items-center gap-2 mb-6">
                <div className="w-6 h-6 bg-blue-600 rounded flex items-center justify-center">
                  <HistoryIcon />
                </div>
                <h2 className="text-lg font-bold text-gray-900">Search History</h2>
              </div>

              {historyLoading && (
                <div className="flex justify-center py-4">
                  <div className="w-6 h-6 border-2 border-gray-200 border-t-blue-600 rounded-full animate-spin" />
                </div>
              )}

              {!historyLoading && history.length === 0 && (
                <div className="text-center py-8 text-gray-500">
                  <p>No search history yet.</p>
                  <p className="text-sm">Search for a city to see it here.</p>
                </div>
              )}

              {!historyLoading && history.length > 0 && (
                <div className="space-y-3">
                  {history.map((record) => (
                    <div
                      key={record.id}
                      className="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 border border-transparent hover:border-gray-200 transition-all cursor-pointer group"
                      onClick={() => handleSelectHistory(record)}
                    >
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <p className="font-medium text-gray-900 group-hover:text-blue-600 transition-colors">
                            {record.city}
                          </p>
                          {record.country && (
                            <span className="text-xs text-gray-500">{record.country}</span>
                          )}
                        </div>
                        <p className="text-sm text-gray-500 capitalize mt-1">
                          {getWeatherDescription(record.weather_code)}
                        </p>
                        <p className="text-sm text-gray-900 font-medium">
                          {record.temperature}°C
                        </p>
                      </div>
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          handleDelete(record.id)
                        }}
                        aria-label={`Delete weather record for ${record.city}`}
                        className="text-gray-400 hover:text-red-600 transition-colors p-1"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </div>
      </main>

      <footer className="bg-white border-t border-gray-200 py-8 mt-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-3">
          <p className="text-center text-sm text-gray-500">
            Weather Intelligence &bull; Powered by Open-Meteo API
          </p>
          <p className="text-center text-sm font-medium text-gray-700">
            Built by Sourav S. &bull; Software Engineer Intern – AI/ML Technical Assessment
          </p>
          <div className="max-w-3xl mx-auto text-center">
            <h2 className="text-sm font-semibold text-gray-800">About Product Manager Accelerator</h2>
            <p className="mt-1 text-sm leading-6 text-gray-600">
              Product Manager Accelerator supports product management professionals at different career stages,
              from students pursuing entry-level roles to experienced product leaders. Its programs focus on
              product-management and leadership skills through career guidance, training, interview preparation,
              mentorship, and a professional community.
              {" "}
              <a
                href="https://www.linkedin.com/school/pmaccelerator/"
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-blue-600 hover:text-blue-700 underline"
              >
                Learn about PM Accelerator
              </a>
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}

function WeatherIcon({ code }: { code: number }) {
  const Icon = getWeatherIcon(code)
  return <Icon className="w-8 h-8 text-gray-600" />
}