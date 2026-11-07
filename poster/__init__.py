"""Platform posters. Each exposes post(cfg, file_path, details) -> platform post id.

Raise PostError when the platform definitely refused (safe to retry later), PostUncertain when the outcome is unknown
(timeout after the upload started): that one is never retried automatically, to avoid a duplicate public post.
"""


class PostError(Exception):
    pass


class PostUncertain(PostError):
    pass


def posters(cfg, dry_run=False):
    """{platform: module-like object} for every platform enabled in the config."""
    from poster import facebook, fake, instagram, youtube

    real = {"youtube": youtube, "facebook": facebook, "instagram": instagram}
    return {name: (fake.Fake(name) if dry_run else real[name]) for name, on in cfg["platforms"].items() if on}
