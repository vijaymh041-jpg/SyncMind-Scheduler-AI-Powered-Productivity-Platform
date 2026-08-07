const BASE_URL = '';

export const fetchAPI = async (endpoint, options = {}) => {
    const token = localStorage.getItem('token');
    
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers,
    };

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(endpoint, {
        ...options,
        headers,
    });

    // Security check: Did the backend actually return JSON?
    const contentType = response.headers.get("content-type");
    if (!contentType || !contentType.includes("application/json")) {
        const textError = await response.text();
        console.error("Raw Backend Crash Log:", textError);
        throw new Error(`Server Error (${response.status}): The backend crashed. Check your Docker terminal logs.`);
    }

    const data = await response.json();
    
    if (!response.ok) {
        throw new Error(data.error || 'API Request Failed');
    }
    
    return data;
};