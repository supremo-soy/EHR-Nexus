"""Bounded format validation. This is not an antivirus or malware clearance."""
from io import BytesIO
from pathlib import PurePosixPath
import zipfile

def safe_document(raw, extension):
    try:
        if extension == 'pdf':
            import fitz
            with fitz.open(stream=raw, filetype='pdf') as document:
                if document.is_encrypted or not 0 < len(document) <= 200 or document.xref_length() > 10000:
                    return False
                catalog = document.pdf_catalog()
                for key in ('OpenAction','AA','Names/JavaScript','Names/EmbeddedFiles','AcroForm/XFA'):
                    if document.xref_get_key(catalog,key)[0] != 'null': return False
                for xref in range(1,document.xref_length()):
                    if document.xref_get_key(xref,'S')[1] in ('/JavaScript','/Launch','/SubmitForm','/ImportData'):
                        return False
                return True
        if extension == 'docx':
            with zipfile.ZipFile(BytesIO(raw)) as archive:
                entries=archive.infolist()
                if len(entries)>1000 or sum(e.file_size for e in entries)>32*1024*1024: return False
                names={e.filename for e in entries}
                if not {'[Content_Types].xml','word/document.xml'}.issubset(names): return False
                for entry in entries:
                    name=entry.filename.lower()
                    if entry.flag_bits & 1 or entry.file_size>8*1024*1024 or entry.file_size>100*max(entry.compress_size,1): return False
                    if PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts or '\\' in name: return False
                    if any(part in name for part in ('vbaproject','activex/','embeddings/')): return False
                    # Reading verifies CRC; nothing is extracted to disk.
                    content=archive.read(entry)
                    if name.endswith('.xml') or name.endswith('.rels'):
                        from xml.etree import ElementTree
                        if b'<!DOCTYPE' in content.upper() or b'<!ENTITY' in content.upper():return False
                        tree=ElementTree.fromstring(content)
                        if name=='[content_types].xml' and b'macroenabled' in content.lower():return False
                        if name.endswith('.rels') and any(node.attrib.get('TargetMode','').lower()=='external' and not node.attrib.get('Type','').endswith('/hyperlink') for node in tree):return False
                return True
        if extension in ('png','jpg','jpeg','jfif','webp','bmp'):
            from PIL import Image
            with Image.open(BytesIO(raw)) as image:
                expected={'png':'PNG','jpg':'JPEG','jpeg':'JPEG','jfif':'JPEG','webp':'WEBP','bmp':'BMP'}
                if image.format!=expected[extension] or image.width*image.height>16000000 or getattr(image,'n_frames',1)>1: return False
                image.verify()
            return True
        return False
    except Exception:
        return False
