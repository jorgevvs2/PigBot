import drawing from "../assets/logo/pigbot-horizontal.svg?raw";

let letter = 0;
/** Each letter knows its place, to move one after the other. */
export const LOGO = drawing.replace(/class="letra"/g, (found) => `${found} style="--i:${letter++}"`);
