import urllib.request
import urllib.parse
import json
from typing import Dict, Any, Optional

class EerlyHRPluginAdapter:
    """Integration Adapter for Eerly Studio to interface with Eerly HR ERP over REST.
    Adheres strictly to the architectural boundary: zero database coupling, zero model imports, 
    and pure REST interface communication authenticated via API key headers.
    """
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def _request(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as e:
            raise RuntimeError(f"EerlyHRAdapterError: Failed to request {method} {url}: {e}")

    def create_employee(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Registers a new employee inside Eerly HR ERP."""
        return self._request("POST", "/api/v1/auth/employees", data)

    def mark_attendance(self, employee_id: str, clock_data: Dict[str, Any]) -> Dict[str, Any]:
        """Submits clock-in/out records for an employee."""
        payload = {**clock_data, "employee_id": employee_id}
        return self._request("POST", "/api/v1/hr/attendance", payload)

    def request_leave(self, employee_id: str, leave_data: Dict[str, Any]) -> Dict[str, Any]:
        """Submits a leave request for an employee."""
        payload = {**leave_data, "employee_id": employee_id}
        return self._request("POST", "/api/v1/hr/leaves", payload)

    def get_health_status(self) -> Dict[str, Any]:
        """Checks liveness of the Eerly HR ERP."""
        return self._request("GET", "/api/v1/health/liveness")
