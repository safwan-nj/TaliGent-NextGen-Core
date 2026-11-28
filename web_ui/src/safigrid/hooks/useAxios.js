import { useState, useEffect, useCallback } from 'react'
import axios from 'axios'

const apiClient = axios.create({
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
})

export function useAxios(url, options = {}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const { immediate = true, params = {} } = options

  const fetchData = useCallback(async (overrideUrl) => {
    if (!overrideUrl && !url) return

    setLoading(true)
    setError(null)

    try {
      const response = await apiClient.get(overrideUrl || url, { params })
      setData(response.data)
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to fetch data')
    } finally {
      setLoading(false)
    }
  }, [url, params])

  useEffect(() => {
    if (immediate && url) {
      fetchData()
    }
  }, [immediate, url, fetchData])

  return { data, loading, error, refetch: fetchData }
}
