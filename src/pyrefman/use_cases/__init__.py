"""The use cases behind the façade, one collaborator per thing a caller can do.

``ReferenceManager`` stays the one public entry point; these modules hold the work it
composes. Nothing here is part of the published API, so a caller imports the façade and
never a collaborator.
"""
