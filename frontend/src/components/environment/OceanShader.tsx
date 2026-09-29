import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'

const vertexShader = `
uniform float uTime;
varying vec2 vUv;
varying vec3 vWorldPos;
varying float vWaveHeight;
varying float vWaveSteep;

void main(){
  vUv = uv;
  vec3 p = position;

  float t = uTime * 0.35;

  float w = 0.0;
  w += sin(p.x * 0.035 + t * 0.6)  * 0.32;
  w += sin(p.y * 0.05  + t * 0.45) * 0.24;
  w += sin((p.x + p.y) * 0.028 + t * 0.3) * 0.18;
  w += sin((p.x - p.y) * 0.04  + t * 0.8) * 0.12;
  w += sin(p.x * 0.09  + t * 1.2) * 0.06;
  w += sin(p.y * 0.11  + t * 1.0) * 0.05;
  w += sin((p.x * 0.7 + p.y * 1.3) * 0.06 + t * 0.55) * 0.07;

  vWaveHeight = w;
  vWaveSteep = abs(sin(p.x * 0.035 + t * 0.6)) * 0.6
             + abs(sin(p.y * 0.05  + t * 0.45)) * 0.4;
  p.z = w;

  vec4 worldPos = modelMatrix * vec4(p, 1.0);
  vWorldPos = worldPos.xyz;
  gl_Position = projectionMatrix * viewMatrix * worldPos;
}
`

const fragmentShader = `
uniform float uTime;
uniform vec3 uDeepColor;
uniform vec3 uShallowColor;
uniform vec3 uFoamColor;
uniform vec3 uFogColor;
uniform float uFogNear;
uniform float uFogFar;
varying vec2 vUv;
varying vec3 vWorldPos;
varying float vWaveHeight;
varying float vWaveSteep;

void main(){
  float t = uTime * 0.35;
  vec2 p = vWorldPos.xy;

  float dx = 0.6;
  float wx = 0.0;
  wx += sin((p.x+dx) * 0.035 + t * 0.6)  * 0.32;
  wx += sin(p.y * 0.05  + t * 0.45) * 0.24;
  wx += sin((p.x+dx + p.y) * 0.028 + t * 0.3) * 0.18;
  wx += sin((p.x+dx - p.y) * 0.04  + t * 0.8) * 0.12;

  float dy = 0.6;
  float wy = 0.0;
  wy += sin(p.x * 0.035 + t * 0.6)  * 0.32;
  wy += sin((p.y+dy) * 0.05  + t * 0.45) * 0.24;
  wy += sin((p.x + p.y+dy) * 0.028 + t * 0.3) * 0.18;
  wy += sin((p.x - (p.y+dy)) * 0.04  + t * 0.8) * 0.12;

  vec3 n = normalize(vec3(wx, wy, 1.0));

  vec3 lightDir = normalize(vec3(0.2, 0.8, 0.4));
  float diff = max(dot(n, lightDir), 0.0);

  vec3 viewDir = normalize(cameraPosition - vWorldPos);
  vec3 halfDir = normalize(lightDir + viewDir);
  float spec = pow(max(dot(n, halfDir), 0.0), 60.0) * 0.9;

  float fresnel = pow(1.0 - max(dot(viewDir, n), 0.0), 3.0) * 0.45;

  vec3 color = mix(uDeepColor, uShallowColor, fresnel + diff * 0.35);
  color += vec3(spec) * vec3(1.0, 1.0, 1.0);

  float waveHighlight = smoothstep(0.05, 0.20, vWaveHeight) * 0.12;
  color += vec3(waveHighlight) * vec3(0.6, 0.8, 1.0);

  float foam = smoothstep(0.12, 0.28, vWaveHeight) * vWaveSteep * 0.25;
  color = mix(color, uFoamColor, foam);

  float dist = length(vWorldPos.xy);
  float fogFactor = smoothstep(uFogNear, uFogFar, dist);
  color = mix(color, uFogColor, fogFactor);

  gl_FragColor = vec4(color, 1.0);
}
`

interface OceanShaderProps {
  reducedMotion?: boolean
}

export function OceanShader({ reducedMotion = false }: OceanShaderProps) {
  const matRef = useRef<THREE.ShaderMaterial>(null)

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uDeepColor: { value: new THREE.Color('#0c4a78') },
      uShallowColor: { value: new THREE.Color('#3098d0') },
      uFoamColor: { value: new THREE.Color('#e8f4ff') },
      uFogColor: { value: new THREE.Color('#7ab8d8') },
      uFogNear: { value: 55.0 },
      uFogFar: { value: 110.0 },
    }),
    [],
  )

  useFrame((_, delta) => {
    if (matRef.current && !reducedMotion) {
      matRef.current.uniforms.uTime!.value += delta
    }
  })

  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.2, 0]}>
      <planeGeometry args={[220, 220, 280, 280]} />
      <shaderMaterial
        ref={matRef}
        vertexShader={vertexShader}
        fragmentShader={fragmentShader}
        uniforms={uniforms}
        side={THREE.DoubleSide}
      />
    </mesh>
  )
}
