/**
 * MOCK: apiCall function.
 * This is the corrected version that sends the auth token.
 */
export const apiCall = async (url, options = {}) => { // Set default options
  const baseUrl = "http://127.0.0.1:5000/api";
  
  // 1. Get the token from localStorage (or wherever you store it)
  const token = localStorage.getItem("access_token");

  // 2. Prepare headers
  const headers = {
    // Add default headers
    'Content-Type': 'application/json',
    // Spread any headers already in the 'options' object
    ...options.headers,
  };

  // 3. If a token exists, add it to the Authorization header
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  // 4. Build the final config for the fetch call
  const config = {
    ...options, // Pass through method (POST, etc.), body
    headers: headers, // Use our new combined headers
  };
  
  // 5. Make the request
  const response = await fetch(baseUrl + url, config);
  
  if (!response.ok) {
    const errorData = await response.json();
    // Use the specific error from Flask if available (e.g., "Invalid token")
    let errorMessage = errorData.error || errorData.message || "API call failed";
    
    // Flask-JWT-Extended often sends 'msg' for errors
    if (errorData.msg) {
        errorMessage = errorData.msg;
    }

    // Handle 401 Unauthorized specifically
    if (response.status === 401) {
        errorMessage = `Unauthorized: ${errorMessage}`;
        // You could also trigger a logout here
        // onLogout(); 
    }

    throw new Error(errorMessage);
  }
  
  // Handle 204 No Content responses (if any)
  if (response.status === 204) {
    return null;
  }

  return response.json();
};