"""Prevent the public test clinic from reading an existing clinic's records."""
class PilotClinic:
    """Only the two pilot clinical tables can be addressed by application code."""
    _tables = {
        "consultations": "medica_pilot_consultations",
        "medica_audit_events": "medica_pilot_audit_events",
    }

    def __init__(self, client):
        self._client = client

    def table(self, logical_name):
        if logical_name not in self._tables:
            raise ValueError("This table is outside the connected pilot.")
        return self._client.table(self._tables[logical_name])
