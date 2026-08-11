// Point exactly to the Nginx Gateway on port 5000
const BASE_URL = 'http://localhost:5000';

export const fetchAPI = async (endpoint, options = {}) => {
    const token = localStorage.getItem('token');
    
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers,
    };

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(`${BASE_URL}${endpoint}`, {
        ...options,
        headers,
    });

    const contentType = response.headers.get("content-type");
    if (!contentType || !contentType.includes("application/json")) {
        const textError = await response.text();
        console.error("Raw Backend Crash Log:", textError);
        throw new Error(`Server Error (${response.status}): Kaspersky or Proxy blocked the connection.`);
    }

    const data = await response.json();
    
    if (!response.ok) {
        if (response.status === 409) {
            throw new Error(data.error || 'Time conflict detected.');
        }
        throw new Error(data.error || 'API Request Failed');
    }
    
    return data;
};