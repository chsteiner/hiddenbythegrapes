// Page counter (GoatCounter, no cookies). Runs only on the live domain,
// so that visits to the staging or a local copy are not counted.
// The host goes in front of the path because the archive counts into the
// same GoatCounter site: "hiddenbythegrapes.com/rider.html".
(function () {
  if (!/(^|\.)hiddenbythegrapes\.com$/.test(location.hostname)) return;
  window.goatcounter = {
    path: function (p) { return location.host + p; }
  };
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://gc.zgo.at/count.js';
  s.setAttribute('data-goatcounter', 'https://hiddenbythegrapes.goatcounter.com/count');
  document.head.appendChild(s);
})();
