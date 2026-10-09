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
    if not isinstance(vitals, dict):
        return False, "Vitals must be an object"
    from clinical_core.risk_scores import measured, first, systolic
    try:
        for keys, units, low, high in ((('hr','heart_rate'),('bpm','/min','beats/min'),1,300),
                                     (('rr','respiration_rate'),('bpm','/min','breaths/min'),1,100),
                                     (('spo2','oxygen_saturation'),('%',),1,100)):
            value=first(vitals,*keys)
            if value is not None:
                try:
                    measured(value,units,low,high)
                except ValueError as exc:
                    label = 'Heart rate' if keys[0] == 'hr' else keys[0]
                    raise ValueError(label + ': ' + str(exc)) from exc
        if first(vitals,'bp','systolic','blood_pressure') is not None:
            systolic(vitals)
        temperature=first(vitals,'temp','temperature')
        if temperature is not None:
            unit=vitals.get('temperatureUnit','C')
            if isinstance(temperature,dict):
                unit=temperature.get('unit')
            elif isinstance(temperature,str) and temperature.strip()[-1:].upper() in ('C','F'):
                unit=temperature.strip()[-1].upper()
            value=measured(temperature,('C','F','c','f','\u00b0C','\u00b0F'),1,150)
            unit=str(unit).upper()
            if unit in ('F','\u00b0F'):
                value=(value-32)*5/9
            elif unit not in ('C','\u00b0C'):
                raise ValueError('Unsupported temperature unit')
            measured(value,(),25,45)
        sugar=first(vitals,'blood_sugar','sugar')
        if sugar is not None:
            unit=sugar.get('unit','mg/dL') if isinstance(sugar,dict) else 'mmol/L' if 'mmol/l' in str(sugar).lower() else 'mg/dL'
            value=measured(sugar,('mg/dL','mmol/L','mg/dl','mmol/l'),.1,800)
            if unit=='mmol/L':value*=18.018
            measured(value,(),.1,800)
        for key in ('supplementalOxygen','scale2Authorized','hypercapnicRespiratoryFailure'):
            if vitals.get(key) is not None and type(vitals[key]) is not bool:
                raise ValueError(key+' must be boolean or null')
        if vitals.get('spo2Scale') is not None and (type(vitals['spo2Scale']) is not int or vitals['spo2Scale'] not in (1,2)):
            raise ValueError('Unsupported SpO2 scale')
        if vitals.get('consciousness') not in (None,'','A','C','V','P','U','alert','new confusion','voice','pain','unresponsive'):
            raise ValueError('Record ACVPU explicitly')
    except (ValueError,TypeError) as exc:
        return False, 'Invalid measured vital or unit: '+str(exc)
    return True, ''
