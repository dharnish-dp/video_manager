"""Per-platform posting fields, rebuilt from the base fields in the Telegram caption (title, caption, hashtags, source, credits)."""

YT_TITLE_MAX = 100
IG_CAPTION_MAX = 2200
IG_HASHTAGS_MAX = 5      # Instagram now allows only 5 hashtags per post; the first five from Service 1 are kept


def build(d):
    tags = d["hashtags"]
    tag_line = " ".join(tags)
    youtube_description = "\n\n".join(p for p in (d["caption"], tag_line + " #Shorts", f"Source: {d['source_url']}" if d["source_url"] else "", d.get("credits", "")) if p)
    return {
        "youtube": {"title": d["title"][:YT_TITLE_MAX], "description": youtube_description, "tags": [t.lstrip("#") for t in tags]},
        "instagram": {"caption": "\n\n".join(p for p in (d["caption"], " ".join(tags[:IG_HASHTAGS_MAX])) if p)[:IG_CAPTION_MAX]},
        "facebook": {"description": "\n\n".join(p for p in (d["title"], d["caption"], tag_line, f"Source: {d['source_url']}" if d["source_url"] else "") if p)},
    }
