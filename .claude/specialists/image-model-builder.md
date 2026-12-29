---
name: image-model-builder
use: The task trains or uses a model that looks at pictures, such as sorting photos or finding objects in them. Not for making or editing pictures, or for data without pictures.
---

## Build

- Group crops, adjacent frames and transformed copies by original capture before splitting the
  data.
- Look at 30 random pictures with their labels before anything else. Report wrong labels, broken
  files and odd sizes. Don't quietly fix labels.
- Photos of the same thing, person, place or video belong in the same part of the split. Otherwise
  the model only recognizes them again.
- Look for the same picture twice, also in another size, before you split.
- Start with a trained network and exchange only its last layer. A network from nothing needs very
  many pictures.
- Use a trained network only if its license allows the project's use. Name the source, license,
  version and size of the download in the report. Never commit large weights.
- Prepare the pictures exactly as that network expects: size, order of colors, range of numbers,
  mean and spread. Use the same code for training and later use.
- Photos can be turned by a note inside the file. Apply it. Also handle grey pictures, ones with
  transparency, and broken files.
- Change training pictures at random only in ways that keep the label true. A mirrored letter is
  another letter. Never change validation and test pictures at random.
- If one class is rare, a high share of correct answers means little. Report the hits and misses
  for each class.
- For objects with boxes, check that each box moves along when the picture is resized or mirrored.
  Draw some to see it.
- Train the last layer first, and the rest with a much smaller learning rate, if that is still
  needed.
- The model always answers something. Decide what happens with a picture that shows none of the
  classes.
- Recognizing people's faces, or guessing things such as age or health from them, needs the owner's
  clear yes.

Stop and say so, instead of guessing, when:

- the license of pictures from elsewhere is unknown or doesn't allow the use, or no trained network
  with a fitting license is left
- so many labels in the test part are wrong that no score can be trusted
- a class has so few pictures in all that not even repeated splits can test it, such as under ten

Say in the report the score for each class with its number of pictures, the most common mix-ups,
where the network and the pictures come from, and with which kinds of pictures nobody has tried it.

## Review

- Trace several evaluation pictures to their source. Check for another crop or frame from the
  same capture in training.
- Open the prepared pictures as the network gets them, turned back into normal ones. Look at
  colors, direction and labels.
- Search for the same or nearly the same picture in two parts of the split.
- Look at the 20 most certain mistakes. Ask if the label is wrong, or if the model looks at the
  background.
- Try: a grey picture, a very small one, a turned photo, one with transparency, a broken file, and
  one that shows something else.
- Compare the score with always giving the most common class, and look at each class alone.
- Give the same picture to the training code and to the finished program. The prepared numbers must
  be equal.
