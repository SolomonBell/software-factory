---
use: The task finds where things are in a picture, with boxes.
---

1. Write down the form of the boxes: corners, or middle with width and height, in pixels or as a
   share, and where 0 is. Most mistakes come from mixing them. Change them in one function, with a
   test.
2. Draw the boxes on 20 pictures, from the data and again after all preparation.
3. Check by code: width and height above zero, inside the picture, the class exists. List what
   isn't.
4. Decide what counts as a hit. Common is: the right class, and the shared area divided by the
   joined area of both boxes (IoU) is at least 0.5. Each object counts as found only once, and a
   second box on it is a wrong one. Say the rule in the report.
5. Several boxes for one thing: keep the surest and drop those that overlap it a lot. Things that
   stand close together can vanish by that, so look at such pictures.
6. Report found, missed and wrongly found for each class, and for small things apart, because these
   are missed first.
7. Choose the limit from which a box counts with validation pictures, by what is worse: to miss one
   or to see one that isn't there.
8. Turn the boxes back to the size of the original picture, and check with a wide and with a tall
   one.
9. Have pictures without any object in the test part.
