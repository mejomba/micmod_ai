/* Calendar presentation follows the portal's existing language preference.
 * No rate requests, form events, payment calculations, or persisted values.
 */
(function () {
  'use strict';
  function init() {
    const strip = document.querySelector('#sac-root .sac-rmb-strip');
    if (!strip || strip.dataset.rmbLanguageBound === '1') return;
    strip.dataset.rmbLanguageBound = '1';
    const apply = lang => { strip.dataset.rmbLanguage = lang === 'en' ? 'en' : 'fa'; };
    let stored;
    try { stored = localStorage.getItem('Dason-language'); } catch (_) {}
    apply(stored === 'en' || stored === 'fa' ? stored : document.documentElement.lang);
    // The global translator changes html.lang after loading its language JSON.
    new MutationObserver(() => apply(document.documentElement.lang)).observe(
      document.documentElement, {attributes:true, attributeFilter:['lang']});
    document.addEventListener('click', event => {
      const language = event.target.closest && event.target.closest('.language[data-lang]');
      if (language && ['en','fa'].includes(language.dataset.lang)) apply(language.dataset.lang);
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
