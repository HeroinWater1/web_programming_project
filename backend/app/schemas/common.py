# Assignment 6: SKIP — already defended in assignment 5 (Pydantic schemas didn't change)
"""Types shared by several schemas."""

from typing import Annotated

from pydantic import Field

# Coordinates must be inside Almaty (with the mountains: Medeu, Shymbulak, Kaskelen)
Latitude = Annotated[float, Field(ge=43.0, le=43.45, examples=[43.2389])]
Longitude = Annotated[float, Field(ge=76.6, le=77.2, examples=[76.9286])]
