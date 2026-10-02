"""
Unit tests for data validation and schema sanitization in EHR Nexus.
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.validators import validate_schema, whitelist_fields, validate_vitals

class TestValidators(unittest.TestCase):

    def test_whitelist_fields_strips_mass_assignment(self):
        """Verify that unexpected keys (like role, id, uid) are stripped."""
        payload = {
            "name": "Jane Doe",
            "age": 30,
            "role": "Administrator",
            "id": "hacked-id",
            "isAdmin": True
        }
        allowed = ["name", "age"]
        sanitized = whitelist_fields(payload, allowed)
        self.assertEqual(sanitized, {"name": "Jane Doe", "age": 30})
        self.assertNotIn("role", sanitized)
        self.assertNotIn("id", sanitized)
        self.assertNotIn("isAdmin", sanitized)

    def test_validate_schema_required_fields(self):
        """Verify schema rejection when required fields are missing."""
        payload = {"name": "John"}
        valid, err = validate_schema(payload, required_fields=["name", "date"])
        self.assertFalse(valid)
        self.assertIn("date", err)

        valid, err = validate_schema({"name": "John", "date": "2026-10-02"}, required_fields=["name", "date"])
        self.assertTrue(valid)

    def test_validate_vitals_ranges(self):
        """Verify vital sign limits."""
        # Unrealistic heart rate
        valid, err = validate_vitals({"heart_rate": 400})
        self.assertFalse(valid)
        self.assertIn("Heart rate", err)

        # Normal vitals
        valid, err = validate_vitals({"heart_rate": 75, "temp": 37.0})
        self.assertTrue(valid)

if __name__ == '__main__':
    unittest.main()
