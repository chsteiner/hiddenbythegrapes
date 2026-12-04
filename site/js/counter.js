// Page counter (GoatCounter, no cookies). Runs only on the live domain,
// so that visits to the staging or a local copy are not counted.
// The host goes in front of the path because the archive counts into the
// same GoatCounter site: "hiddenbythegrapes.com/rider.html". A trailing
// index.html is dropped so that "/" and "/index.html" are one line.
(function () {
  if (!/(^|\.)hiddenbythegrapes\.com$/.test(location.hostname)) return;
  window.goatcounter = {
    path: function (p) { return location.host + p.replace(/(^|\/)index\.html(?=$|\?)/, '$1'); }
  };
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://gc.zgo.at/count.js';
  s.setAttribute('data-goatcounter', 'https://hiddenbythegrapes.goatcounter.com/count');
  document.head.appendChild(s);
})();
