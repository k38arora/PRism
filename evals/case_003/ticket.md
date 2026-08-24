# MEDIA-57 — Let users upload a profile avatar

## Description
Users can currently only pick from eight preset avatars. Support gets a steady
trickle of requests to upload a real photo, so we want a straightforward upload
on the profile settings page.

Infra asked us to be strict about what we accept, since these objects go
straight into the public avatars bucket and are served from our CDN.

## Acceptance Criteria
- AC-1: Only JPEG, PNG and WebP images are accepted.
- AC-2: Images larger than 10 MB are rejected.
- AC-3: A rejected upload returns HTTP 400 with a message explaining why it was rejected.

## Comments
- infra-dana: Our CDN bill went up 30% last quarter. Please enforce the size limit at the API, not just in the browser, people will curl this endpoint.
- design: Users upload straight off their phone, so plenty of filenames will come through as IMG_4821.JPG or similar.
