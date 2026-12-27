# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- Primary: the owner. Mostly glances at the phone to see what the miner is doing, and sets up rules on a computer.
- Secondary: friends who set the project up from the repository and know nothing about it yet.

## Product Purpose

A self-hosted miner collects Twitch channel points, watch streaks and drops. The panel shows what it is watching and what that brings, and sets everything up without files or a terminal. Success: one look answers "is it running, what is it watching, what came in?".

## Positioning

Twitch counts at most two channels at a time. The panel makes these two slots visible: who has them and why.

## Operating Context

Docker on the owner's server, reached over HTTPS with a self-signed certificate, often through Tailscale. Runs for months; the panel is opened several times a day for a few seconds.

## Capabilities and Constraints

- Eight areas: Overview, Channels, Drops, Bets, Rules, Alerts, Log, System.
- Vanilla JavaScript modules, no build step, no outside sources at runtime. The CSP only allows `'self'` and `data:` images, no inline scripts and no inline styles in HTML (styles through the CSSOM are fine).
- The interface is German and English. German addresses people with "du".
- Hundreds of channels must stay smooth.

## Brand Commitments

- Binding: the whole panel in Material 3 Expressive with Material You (dynamic colors).
- The logo is a little miner with a helmet, a lamp and two eyes, one for each channel Twitch counts. It follows the chosen color.
- Name and logo can be changed per installation.

## Evidence on Hand

Use only demo data from `tools/demo.py` for screenshots, never real account data.

## Product Principles

1. State first, settings second.
2. A restart never resets numbers.
3. Every setting explains in one sentence what it does.
4. Nothing that contains credentials leaves the server.

## Accessibility & Inclusion

Works with keyboard and screen reader, contrast meets WCAG AA, `prefers-reduced-motion` is respected.
