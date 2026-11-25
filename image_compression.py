
# The used compression method:
# The program opens the uploded image
# Setup: Save pictures with correct orientation
# Images can be stored sidewise, with instruction "Rotate 90° before display". This is solved by Rotating upright if needed
# Goal: Save pictures as JPEG with default 75 quality (assuming less space and informing user if not the case)
# JPEG can not store empty areas (transparent). This is solved by adding white background if needed


# Code:
# Including the required libraries
from io import BytesIO # To read & write bytes as object file
from PIL import Image, ImageOps # pillow package (Image -> open & create pictures, ImageOps -> orientation)


def compress_image(image_bytes, quality=75):

  # Quality should be an integer between [1, 95], otherwise, error is raised
  if type(quality) is not int or not 1 <= quality <= 95:
    raise ValueError("JPEG quality must be an integer from 1 to 95.")

  # Opening the picture & fixing the orintation if needed
  with Image.open(BytesIO(image_bytes)) as source:
    image = ImageOps.exif_transpose(source)

    # If the picture has empty areas, fill it with white background
    if "A" in image.getbands() or "transparency" in image.info:
      rgba = image.convert("RGBA") # A in RGBA stands Alpha, which is how much of the picture we can see (not empty)
      rgb = Image.new("RGB", rgba.size, "white")
      rgb.paste(rgba, mask=rgba.getchannel("A")) # place the white background based on Alpha information

    # Taking the picture with its original colors (No white background)
    else:
      rgb = image.convert("RGB")

  # Creating empty file called output and saving the new JPEG in it
  with BytesIO() as output:
    rgb.save(output, format="JPEG", quality=quality, optimize=True)

    # The Generated JPEG bytes
    jpeg_bytes = output.getvalue()

  # Informing the user if the generated image is really less in size
  note = None
  if len(jpeg_bytes) >= len(image_bytes):
    note = ( f"The original is {len(image_bytes):,} bytes and the JPEG is "
             f"{len(jpeg_bytes):,} bytes. Keep the original if you want " )

  return jpeg_bytes, note

