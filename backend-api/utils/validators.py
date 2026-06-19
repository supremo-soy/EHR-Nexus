def validate_schema(data, required_fields=None, type_map=None):
    """
    Validates a dictionary payload against required fields and types.
    
    :param data: The dict to validate (e.g. request.json)
    :param required_fields: List of strings that must be keys in data
    :param type_map: Dict mapping keys to Python types, e.g. {'age': int, 'allergies': list}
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
                # Handle cases where multiple types are allowed (e.g. int or float)
                if not isinstance(data[field], expected_type):
                    # Exception for strings that are numbers if expected is int/float?
                    # No, strict typing is better.
                    type_names = expected_type.__name__ if not isinstance(expected_type, tuple) else ' or '.join([t.__name__ for t in expected_type])
                    return False, f"Invalid type for field '{field}'. Expected {type_names}"
                    
    return True, ""
