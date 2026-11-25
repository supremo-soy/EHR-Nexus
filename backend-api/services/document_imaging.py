"""Page geometry for photographed lab reports: find the sheet, flatten it and turn it the right way up.

Geometry only. Nothing here reads or changes a result; each step keeps the original image when it is not sure,
and both OCR engines must still agree on every value afterwards.
"""

MINIMUM_PAGE_SHARE = .25   # a sheet smaller than this is more likely something else in the picture
MAXIMUM_PAGE_SHARE = .97   # the sheet already fills the picture
DETECTION_SIZE = 1100      # longest side used to find text lines
ORIENTATION_LINES = 8      # longest lines read in each direction to tell which way up the page is
ORIENTATION_MARGIN = 1.35  # upside down must read this much better than the picture as taken


def _ordered(points):
    """Corners as top-left, top-right, bottom-right, bottom-left."""
    import numpy as np
    total, difference = points.sum(axis=1), points[:, 1] - points[:, 0]
    return np.array([points[total.argmin()], points[difference.argmin()], points[total.argmax()], points[difference.argmax()]], dtype='float32')


def _page_corners(gray):
    """Four corners of a bright sheet on a darker background, or None."""
    import cv2
    import numpy as np
    height, width = gray.shape
    blurred = cv2.GaussianBlur(gray, (7, 7), 0)
    _, mask = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), 'uint8'))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((9, 9), 'uint8'))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    hull = cv2.convexHull(contour)
    area, frame = cv2.contourArea(hull), float(width * height)
    if not MINIMUM_PAGE_SHARE * frame <= area <= MAXIMUM_PAGE_SHARE * frame:
        return None
    perimeter = cv2.arcLength(hull, True)
    for tolerance in (.015, .02, .03, .04):
        shape = cv2.approxPolyDP(hull, tolerance * perimeter, True)
        if len(shape) == 4:
            break
    else:
        return None
    corners = _ordered(shape.reshape(4, 2).astype('float32'))
    if len({tuple(corner) for corner in corners}) != 4:
        return None
    # A real sheet fills its four-cornered outline, and its corners are close to square.
    if cv2.contourArea(contour) < .93 * cv2.contourArea(corners):
        return None
    for i in range(4):
        a, b = corners[i - 1] - corners[i], corners[(i + 1) % 4] - corners[i]
        cosine = abs(float(a @ b)) / (float(np.linalg.norm(a)) * float(np.linalg.norm(b)) or 1)
        if cosine > .5:  # sharper than 60 degrees or wider than 120
            return None
    # The sheet must stand out: the background beside it is clearly darker.
    inside = cv2.mean(gray, mask)[0]
    outside = cv2.mean(gray, cv2.bitwise_not(cv2.dilate(mask, np.ones((15, 15), 'uint8'))))[0]
    return corners if inside - outside >= 25 else None


def text_boxes(image, detect):
    """Corner boxes of the text lines, in the coordinates of `image`."""
    from PIL import Image
    scale = min(1.0, DETECTION_SIZE / max(image.size))
    if scale < 1:
        with image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.Resampling.BILINEAR) as small:
            boxes = detect(small)
    else:
        boxes = detect(image)
    return [[(float(x) / scale, float(y) / scale) for x, y in box] for box in boxes]


def flatten_page(image, boxes):
    """(image, changed): the photographed sheet cut out and flattened, or the image unchanged.

    `boxes` are the text lines of the picture. Text outside the sheet that was found means it is only part of the
    page (for example the half that is not in shadow), so nothing is cut.
    """
    import cv2
    import numpy as np
    from PIL import Image
    rgb = np.asarray(image.convert('RGB'))
    height, width = rgb.shape[:2]
    scale = min(1.0, 900 / max(height, width))
    small = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    corners = _page_corners(small)
    if corners is None:
        return image, False
    corners = corners / scale
    # Every corner of every line, not only its middle: a line can begin on the bright half and end in the shadow.
    outline, slack = corners.astype('float32'), .008 * max(height, width)
    if not boxes or any(cv2.pointPolygonTest(outline, (float(x), float(y)), True) < -slack for box in boxes for x, y in box):
        return image, False
    center = corners.mean(axis=0)
    corners = center + (corners - center) * 1.006  # keep text printed close to the edge
    top, right, bottom, left = (float(np.linalg.norm(corners[(i + 1) % 4] - corners[i])) for i in range(4))
    out_width, out_height = round(max(top, bottom)), round(max(left, right))
    if min(out_width, out_height) < 300:
        return image, False
    target = np.array([[0, 0], [out_width - 1, 0], [out_width - 1, out_height - 1], [0, out_height - 1]], dtype='float32')
    matrix = cv2.getPerspectiveTransform(corners.astype('float32'), target)
    flat = cv2.warpPerspective(rgb, matrix, (out_width, out_height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(flat), True


def page_turn(image, boxes, recognize):
    """Degrees (counter-clockwise) that turn the page upright: 0, 90, 180 or 270.

    Lines that run top to bottom mean the page lies on its side. The longest lines are then read in both remaining
    directions with `recognize(image) -> (text, score)`, and the direction that reads clearly better wins.
    """
    def size(box):
        xs, ys = [x for x, _ in box], [y for _, y in box]
        return max(xs) - min(xs), max(ys) - min(ys)
    lines = [(box, *size(box)) for box in boxes]
    wide, tall = [row for row in lines if row[1] > 3 * row[2]], [row for row in lines if row[2] > 3 * row[1]]
    if len(wide) + len(tall) < 3:
        return 0
    sideways = len(tall) > len(wide)
    chosen = sorted(tall if sideways else wide, key=lambda row: -max(row[1], row[2]))[:ORIENTATION_LINES]
    strengths = dict.fromkeys((90, 270) if sideways else (0, 180), 0.0)
    for box, width, height in chosen:
        pad = .25 * min(width, height)
        xs, ys = [x for x, _ in box], [y for _, y in box]
        area = (max(0, round(min(xs) - pad)), max(0, round(min(ys) - pad)), min(image.width, round(max(xs) + pad)), min(image.height, round(max(ys) + pad)))
        if area[2] - area[0] < 4 or area[3] - area[1] < 4:
            continue
        with image.crop(area) as line:
            for angle in strengths:
                with line.rotate(angle, expand=True) as turned:
                    text, score = recognize(turned)
                if any(character.isalnum() for character in text):
                    strengths[angle] += max(0.0, score - .5) * len(text)
    best = max(strengths, key=lambda angle: strengths[angle])
    if strengths[best] < 4:
        return 0
    if sideways:
        other = strengths[360 - best]
        return best if strengths[best] > ORIENTATION_MARGIN * other else 0
    return 180 if best == 180 and strengths[180] > ORIENTATION_MARGIN * strengths[0] else 0
