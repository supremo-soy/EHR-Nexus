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
    """Return actionable field errors without changing or inventing measurements."""
    from clinical_core.input_validation import vital_issues
    issues = vital_issues(vitals)
    return (False, '; '.join(issue['message'] for issue in issues)) if issues else (True, '')
