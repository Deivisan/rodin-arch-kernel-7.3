# Header RX zero — quarentena de inferência (spi7)

SPI é full-duplex: cada byte RX é o que MISO apresentou durante o clock
do byte TX correspondente. Header zerado, sozinho, é compatível com
MISO idle baixo, CS não assertado, clock ausente/gated, device em
reset ou sem fw/config, TX/dummy ou comando errado, framing deslocado,
buffer RX não inicializado, DMA não completado e mismatch CPOL/CPHA.
Offline (HW=0) nenhuma dessas causas é eliminável ou confirmável, e
nenhuma probabilidade é atribuível sem fonte/medição.

Consequências travadas: `conclusao=null`; toda causa
`eliminada=false, confirmada=false, probabilidade=null`; parâmetros
(clock, CPOL/CPHA, CS, dummy, offset, DMA, MISO, TX) todos `null`;
`acoes_permitidas=[]` — retry, raw forçado e probe não são "seguros"
por inferência a partir do zero. O sintoma é herdado da observação
6.6 (touch Goodix, spi1), não é prova de HW no 7.3, não separa
hipóteses e a IRQ observada não vira limiar. Separar causas exige
gate futuro com OK nomeado do Deivison; esta lane não autoriza nada
(`authorizes=false`, `executar=false`, `ensaio=false`, `flip=false`).
