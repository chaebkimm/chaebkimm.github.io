(() => {
  const nav = document.querySelector('.mirror-nav details');
  if (matchMedia('(max-width: 750px)').matches) nav.open = false;
  const packed = document.getElementById('chapter-content');
  if (!packed || !window.DecompressionStream) return;
  async function loadChapter() {
    const bytes = Uint8Array.from(atob(packed.textContent.trim()), c => c.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const content = await new Response(stream).text();
    const main = document.querySelector('.mirror-main');
    main.innerHTML = content;
    if (location.hash) document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();
  }
  loadChapter().catch(() => {});
})();