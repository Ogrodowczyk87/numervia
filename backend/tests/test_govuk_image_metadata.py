import pytest

from app.news.govuk_images import lead_image


@pytest.mark.parametrize('case', ['valid', 'caption', 'foreign', 'http', 'logo', 'malformed', 'not_lead'])
def test_govuk_image_metadata_only_accepts_uncredited_official_lead_images(case):
    url = 'https://assets.publishing.service.gov.uk/media/example/photo.jpg'
    image = {'type': 'lead', 'caption': None, 'sources': {'s630': url}}
    if case == 'caption':
        image['caption'] = 'Copyright stock photographer, all rights reserved'
    elif case == 'foreign':
        image['sources']['s630'] = 'https://example.com/photo.jpg'
    elif case == 'http':
        image['sources']['s630'] = url.replace('https:', 'http:')
    elif case == 'logo':
        image['sources']['s630'] = url.replace('.jpg', '.svg')
    elif case == 'malformed':
        image['sources'] = []
    elif case == 'not_lead':
        image['type'] = 'organisation_logo'
    result = lead_image({'details': {'images': [image]}})
    assert result == (url if case == 'valid' else None)
