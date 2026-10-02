def validate_schema(data, required_fields=None, type_map=None):
    """
    Validates a dictionary payload against required fields and types.
    Supports nested validation when type_map contains a nested dictionary.
    
    :param data: The dict to validate (e.g. request.json)
    :param required_fields: List of strings that must be keys in data
    :param type_map: Dict mapping keys to Python types or nested validation dicts
    :return: (is_valid: bool, error_message: str)
    """
    if not data:
        return False, "No data provided"
        
    if required_fields:
        for field in required_fields:
            if field not in data:
                return False, f"Missing required field: '{field}'"
                
    if type_map:
        for field, expected_type in type_map.items():
            if field in data and data[field] is not None:
                if isinstance(expected_type, dict):
                    # Validate nested dictionary
                    if not isinstance(data[field], dict):
                        return False, f"Invalid type for field '{field}'. Expected dict"
                    # Recursively validate nested dict
                    sub_valid, sub_err = validate_schema(data[field], required_fields=list(expected_type.keys()), type_map=expected_type)
                    if not sub_valid:
                        return False, f"{sub_err}"
                else:
                    if not isinstance(data[field], expected_type):
                        type_names = expected_type.__name__ if not isinstance(expected_type, tuple) else ' or '.join([t.__name__ for t in expected_type])
                        return False, f"Invalid type for field '{field}'. Expected {type_names}"
                        
    return True, ""

def whitelist_fields(data, allowed_fields):
    """
    Strips any keys from data that are not explicitly present in allowed_fields,
    preventing mass assignment vulnerabilities (e.g. overwriting role, uid, internal IDs).
    
    :param data: Input dictionary from request
    :param allowed_fields: Iterable of allowed field names
    :return: Sanitized dictionary containing only allowed keys
    """
    if not isinstance(data, dict):
        return {}
    allowed_set = set(allowed_fields)
    return {k: v for k, v in data.items() if k in allowed_set}

def validate_vitals(vitals):
    """
    Validates vital signs and checks for physiological anomalies (telemetry errors).
    
    :param vitals: Dict containing clinical vitals, e.g. {'heart_rate': 80, 'temp': 37.0}
    :return: (is_valid: bool, error_message: str)
    """
    if not vitals or not isinstance(vitals, dict):
        return True, "" # Skip if empty/invalid type (unspecified vitals are allowed)
        
    try:
        # 1. Validate Heart Rate
        hr = vitals.get('heart_rate') if vitals.get('heart_rate') is not None else vitals.get('hr')
        if hr is not None:
            hr_val = float(str(hr).lower().replace('bpm', '').strip())
            if hr_val <= 0 or hr_val > 300:
                return False, "Telemetry Anomaly: Heart rate falls outside physiological parameters (>300 or <=0 bpm)"
                
        # 2. Validate Body Temperature (Support Celsius and Fahrenheit)
        temp = vitals.get('temp')
        if temp is not None:
            temp_val = float(str(temp).lower().replace('c', '').replace('f', '').strip())
            # Detect scale
            if temp_val > 80: # Must be Fahrenheit
                temp_val = (temp_val - 32) * 5 / 9
            if temp_val < 30.0 or temp_val > 45.0:
                return False, "Telemetry Anomaly: Body temperature falls outside physiological limits (>45°C or <30°C)"
                
        # 3. Validate Blood Sugar
        sugar = vitals.get('blood_sugar') if vitals.get('blood_sugar') is not None else vitals.get('sugar')
        if sugar is not None:
            sugar_val = float(str(sugar).lower().replace('mg/dl', '').replace('mmol/l', '').strip())
            # Convert mmol/L to mg/dL if value is very low (e.g. < 25)
            if sugar_val < 25.0 and 'mmol/l' in str(sugar).lower():
                sugar_val = sugar_val * 18.018
            if sugar_val <= 0 or sugar_val > 800:
                return False, "Telemetry Anomaly: Blood glucose falls outside standard thresholds (>800 or <=0 mg/dL)"
                
    except (ValueError, TypeError) as e:
        return False, f"Invalid vitals format: {str(e)}"
        
    return True, ""
