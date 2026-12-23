export function generate(h){return Array.from({length:h.rows*h.columns},(_,i)=>{const r=Math.floor(i/h.columns),c=i%h.columns;return {id:i+1,row:r+1,number:c+1,x:(c-(h.columns-1)/2)*h.seatGap+(c<h.columns/2?-.4:.4),y:r*h.rise,z:h.firstDistance+r*h.rowGap}})}
export function metrics(s,h){const distance=Math.hypot(s.x,s.z);return {distance,angle:2*Math.atan(h.screenWidth/(2*distance))*180/Math.PI}}
