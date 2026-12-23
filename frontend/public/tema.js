// Aplica el tema antes de pintar para que no parpadee. Va aparte porque la
// política de seguridad no permite scripts escritos dentro del HTML.
var t = localStorage.getItem('tema') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'oscuro' : 'claro')
document.documentElement.dataset.tema = t
