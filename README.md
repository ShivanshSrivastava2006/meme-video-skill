# meme-video

A skill for Claude Code that turns your group chat into a meme video. You give it the chat exports, pick what you find funny, and it does the rest on your computer: finds the jokes, builds the cards, adds an intro, section headers and an outro, and checks the cuts and sound.

It came out of making a meme video for my college batch. The early drafts were bad enough that my friends didn't want to watch them. The final one went down well with the whole class, and what we fixed along the way is written into the skill, so you don't have to work it all out again.

## Using it

```sh
git clone https://github.com/ShivanshSrivastava2006/meme-video-skill
cp -r meme-video-skill/meme-video ~/.claude/skills/
```

Export the chat from WhatsApp, open Claude Code in an empty folder, and say something like:

> Make a meme video from this chat export.

It will ask who the video is for and show you pairs to choose between ("this one or that one?"). If you like, you can also let it look at your liked Shorts or Reels so it knows what you find funny right now. That part is optional.

## What you need

- ffmpeg (with drawtext) and Python 3.9 or newer
- clips, either downloaded with yt-dlp or sent by you
- music: none is included, since popular tracks belong to other people. There are [links to the ones we used](meme-video/references/tracks.md), and it can work out your own from your likes. Four simple sound effects are built in
- ideally, a model that can watch and listen to video. Without one, you have to check the sound yourself

## Before you try it

This is an early version. It has made one video, with a lot of back and forth, and nobody else has used it yet. The scripts are tested on generated clips. I hope a new video takes 2 to 3 hours, but I haven't timed one.

The model reads your chats. Only the rendering stays on your machine.

Ask your friends before you put their names, faces or messages in a video. Film clips and songs belong to other people, and YouTube may flag them.

## Tests

```sh
cd meme-video/scripts && python3 test.py
```

MIT licence.
