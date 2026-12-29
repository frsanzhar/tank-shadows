# Comparison plan

The original 58 crops and all earlier scores are development data. Freeze both methods before reading new centreline labels or running either detector on new imagery. Include the new complete A/B acquisitions wherever the source covers each rim. Look for additional groups of petroleum tanks in a separate tile. Identify crops by acquisition, tile and tank. Record source windows, visual readings and exclusions before scoring. A second pass over the same tank is a new observation, not an independent tank.

* Compare the published 115 threshold with the local contrast detector on identical inputs. Leave the exterior check out of both methods.
* Use the 75th percentile of grayscale inside 0.55 times the annotated radius to define a dark appearance (below 115). This masks the bright rim. It can include shaded bright roofs. It does not identify material or guarantee a readable edge.
* Read the central sun-aligned edge to the nearest 5 pixels on legible images, leaving ambiguous cases blank. This is a visual estimate from the same image, not an operator gauge. Do not score blanks as errors or as zeroes.
* Report total returns, returns on apparent domes, mean absolute difference on common labelled returns, and counts within 10 pixels across **all** labelled cases, including abstentions in the denominator. Ten pixels corresponds to two reading intervals. Show the dark subset and report physical ordering as a separate diagnostic. Compare the same numbers for the development set separately.
* Also rerun the original synthetic design and its dimmed counterpart (pixel values scaled by 0.32). The synthetic comparison checks known geometry but cannot validate field accuracy.
