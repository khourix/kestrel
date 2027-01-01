/* motion's features, loaded after the first paint (audit P6): LazyMotion in main.tsx draws everything still until they arrive. The full
   set, because World's rows slide to a new rank (pages/board.tsx) and domAnimation leaves layout animation out without a word. */
export { domMax as default } from 'motion/react'
