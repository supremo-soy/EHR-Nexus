"""
Unit tests for the Clinical Safety Engine:
Tests medication name normalization, drug-allergy matching, and DDI interaction alerts.
"""

import sys
import os
import unittest

# Add services/ai to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'services', 'ai')))

from safety import normalize_medication_name, monitor_medications

class TestClinicalSafetyEngine(unittest.TestCase):

    def test_normalize_medication_name(self):
        """Verify that dosage forms, units, routes, and frequencies are correctly stripped."""
        self.assertEqual(normalize_medication_name("Amoxicillin 500mg"), "amoxicillin")
        self.assertEqual(normalize_medication_name("Warfarin 5 mg tablet"), "warfarin")
        self.assertEqual(normalize_medication_name("Cephalexin 250mg capsule PO"), "cephalexin")
        self.assertEqual(normalize_medication_name("Metformin 850mg OD"), "metformin")
        self.assertEqual(normalize_medication_name("Aspirin 81 mg"), "acetylsalicylic acid")  # DDInter canonical name
        self.assertEqual(normalize_medication_name("Lisinopril 10mg daily"), "lisinopril")

    def test_direct_and_class_allergy_detection(self):
        """Ensure that dosage-annotated medications trigger severe allergy conflicts."""
        allergies = ["penicillin"]
        new_meds = ["Amoxicillin 500mg oral capsule"]
        current_meds = []
        
        conflicts = monitor_medications(new_meds, current_meds, allergies)
        self.assertTrue(len(conflicts) > 0)
        self.assertTrue(any(c['severity'] == 'CRITICAL' for c in conflicts))
        self.assertTrue(any("Allergy" in c['title'] for c in conflicts))

    def test_penicillin_cephalosporin_cross_reactivity(self):
        """Ensure Penicillin allergy triggers Cephalosporin cross-reactivity warning."""
        allergies = ["penicillin"]
        new_meds = ["Cephalexin 500mg"]
        current_meds = []
        
        conflicts = monitor_medications(new_meds, current_meds, allergies)
        self.assertTrue(len(conflicts) > 0)
        self.assertTrue(any("Cross-Reactivity" in c['title'] for c in conflicts))

    def test_anticoagulant_nsaid_bleeding_risk(self):
        """Ensure Warfarin + Aspirin/Ibuprofen triggers severe hemorrhage alert."""
        allergies = []
        new_meds = ["Ibuprofen 400mg"]
        current_meds = ["Warfarin 5mg"]
        
        conflicts = monitor_medications(new_meds, current_meds, allergies)
        self.assertTrue(len(conflicts) > 0)
        self.assertTrue(any("Bleeding" in c['title'] or "Hemorrhage" in c['title'] for c in conflicts))

    def test_ssri_tramadol_serotonin_syndrome(self):
        """Ensure SSRI + Tramadol triggers serotonin syndrome warning."""
        allergies = []
        new_meds = ["Tramadol 50mg"]
        current_meds = ["Sertraline 50mg"]
        
        conflicts = monitor_medications(new_meds, current_meds, allergies)
        self.assertTrue(len(conflicts) > 0)
        self.assertTrue(any("Serotonin Syndrome" in c['title'] for c in conflicts))

    def test_safe_medication_combination(self):
        """Ensure safe non-interacting medications pass without critical conflicts."""
        allergies = []
        new_meds = ["Acetaminophen 500mg"]
        current_meds = ["Amoxicillin 500mg"]
        
        conflicts = monitor_medications(new_meds, current_meds, allergies)
        self.assertEqual(len(conflicts), 0)

if __name__ == '__main__':
    unittest.main()
