from typing import Annotated

from pydantic import StringConstraints


def words(most: int, least: int = 1):
    """Text a person typed: trimmed, with a length limit."""
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=least, max_length=most)]


PincodeText = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[1-9][0-9]{5}$")]
