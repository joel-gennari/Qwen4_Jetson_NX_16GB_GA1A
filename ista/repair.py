"""Experimental single-function repair requests for the isolated 2K lab."""
from portability.workflows import guided
from quality.ista108.client import request


def focused(question):
    """Keep the caller, example and original constraints together."""
    return question + """

The written rules define correctness. Replace the broken logic wherever necessary. Preserve the caller's interface. Handle boundary inputs even when the example passes.
Begin the reply with ```python on its own line. Give only the requested function and close the fence immediately after it."""


def repair_request(question, *, style="guided", budget=512):
    """Build a payload only. No file access, model call or candidate execution."""
    if type(budget) is not int or budget not in (0,256,512):
        raise ValueError('Choose a tested budget')
    if not isinstance(question,str) or not question.strip():
        raise ValueError('Supply a Python repair request')
    if style=="guided":
        prompt=guided(question)
        if prompt==question:
            raise ValueError("No specialist matched this request. Use direct for an unguided reply.")
    elif style=="focused":
        prompt=focused(question)
    elif style=="direct" and budget==0:
        prompt=question
    else:
        raise ValueError("Choose guided, focused, or direct with budget 0")
    return request(dict(prompt=prompt,budget=budget,limit=1024))
