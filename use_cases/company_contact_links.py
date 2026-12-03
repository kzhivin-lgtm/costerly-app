"""Validated public profile links shared by Contacts and frozen proposals."""
from urllib.parse import urlsplit, urlunsplit

MAP_HOSTS = {
    'google_maps_url': ['google.com','www.google.com','google.co.il','www.google.co.il',
                        'maps.google.com','maps.app.goo.gl','goo.gl'],
    'waze_url': ['waze.com','www.waze.com'],
}
PROFILE_LINKS = [('facebook_url','Facebook'),('linkedin_url','LinkedIn'),('instagram_url','Instagram'),
                 ('google_maps_url','Google Maps'),('waze_url','Waze')]
_SOCIAL_HOSTS = {'facebook_url': ['facebook.com','www.facebook.com'],
    'linkedin_url':['linkedin.com','www.linkedin.com'], 'instagram_url':['instagram.com','www.instagram.com']}


def contact_link(field, value):
    text = str(value or '').strip()
    if not text:
        return ''
    if not text.isascii() or len(text)>2048 or any(c.isspace() or ord(c)<32 for c in text):
        raise ValueError('Enter a valid public contact link')
    parsed = urlsplit(text if '://' in text else 'https://'+text)
    host = str(parsed.hostname or '').lower().rstrip('.')
    if parsed.scheme not in {'http','https'} or parsed.username or parsed.password or parsed.port or not host:
        raise ValueError('Enter a valid public contact link')
    hosts = MAP_HOSTS.get(field) or _SOCIAL_HOSTS.get(field)
    if hosts is not None and host not in hosts:
        raise ValueError('Enter a link to the selected service')
    path = parsed.path.rstrip('/')
    if field=='google_maps_url':
        valid = ((host in {'google.com','www.google.com','google.co.il','www.google.co.il'} and (path=='/maps' or path.startswith('/maps/')))
            or (host=='maps.google.com' and bool(path or parsed.query))
            or (host=='maps.app.goo.gl' and bool(path))
            or (host=='goo.gl' and path.startswith('/maps/')))
        if not valid: raise ValueError('Enter a Google Maps place link')
    elif field=='waze_url':
        if not (path=='/ul' or path.startswith('/ul/') or path.startswith('/live-map/')):
            raise ValueError('Enter a Waze location link')
    elif hosts is not None and not path:
        raise ValueError('Enter a profile link')
    return urlunsplit(('https',host,parsed.path,parsed.query,parsed.fragment))


def public_profile_links(profile):
    links=[]
    for field,label in PROFILE_LINKS:
        try: url=contact_link(field,profile.get(field))
        except (TypeError,ValueError): continue
        if url: links.append((label,url))
    return links


def format_contact_phone(value: object) -> str:
    digits = "".join(character for character in str(value or "") if character.isdigit())
    if digits == "0":
        return "0"
    if digits.startswith("972"):
        digits = digits[3:]
    elif digits.startswith("0"):
        digits = digits[1:]
    if not digits:
        return ""
    if digits.startswith("5"):
        parts = [digits[:2], digits[2:5], digits[5:9]]
    else:
        parts = [digits[:1], digits[1:4], digits[4:8]]
    return "+972 " + " ".join(part for part in parts if part)
