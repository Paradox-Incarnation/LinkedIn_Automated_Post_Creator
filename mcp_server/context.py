from contextvars import ContextVar

tone_var = ContextVar("tone", default="Professional")
emoji_style_var = ContextVar("emoji_style", default="Standard")
post_length_var = ContextVar("post_length", default="Medium")
include_hashtags_var = ContextVar("include_hashtags", default="Yes")
web_search_var = ContextVar("web_search", default=False)
