"""'Attack figures' tab of the Attack Lab: the animated figures of the report's Attack Design section.

The page itself lives in attacks/story/attack_design.html; attacks/attack_story.py fills it with
numbers from the simulator (cached in attacks/results/attack_design.json).
Regenerate after changing the simulator:  python -m attacks.attack_story
"""
import streamlit as st
import streamlit.components.v1 as components

from attacks.attack_story import load_data, page


@st.cache_data(show_spinner='Running the simulator for the attack figures...')
def _page(rebuild=False):
    return page(load_data(rebuild=rebuild))


def render():
    left, right = st.columns([5, 1])
    left.caption('Animated figures for the Attack Design section (No defense vs Majority vote). '
                 'Standalone copy: attacks/results/figures/attack_design.html')
    if right.button('Recompute', help='Re-run the simulator for these figures (about 20 s).'):
        _page.clear()
        st.session_state['story_rebuild'] = True
    html = _page(st.session_state.pop('story_rebuild', False))
    components.html(html, height=2350, scrolling=True)
