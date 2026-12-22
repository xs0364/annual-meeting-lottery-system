<template>
  <!-- 卡通年羊柱：与页面红金节庆风格统一的扁平插画立柱 -->
  <svg class="nyang-pillar-art" viewBox="0 0 240 700" role="img" aria-label="年羊柱">
    <!-- 底部祥云与基座 -->
    <ellipse cx="120" cy="668" rx="96" ry="12" fill="#5c0d0a" opacity=".45" />
    <rect x="22" y="646" width="196" height="26" rx="12" fill="#74120f" stroke="#3f140d" stroke-width="3.2" />
    <rect x="30" y="652" width="180" height="5" rx="2.5" fill="#e5ad4d" opacity=".72" />
    <rect x="44" y="618" width="152" height="36" rx="11" fill="#a3231f" stroke="#3f140d" stroke-width="3.2" />
    <path d="M58 636 q10 -10 20 0 q10 10 20 0 M142 636 q10 -10 20 0 q10 10 20 0" fill="none" stroke="#f3d58d" stroke-width="3" stroke-linecap="round" opacity=".85" />
    <rect x="62" y="594" width="116" height="30" rx="10" fill="#e5ad4d" stroke="#3f140d" stroke-width="3.2" />
    <rect x="70" y="600" width="100" height="7" rx="3.5" fill="#f9e7bd" opacity=".9" />
    <path d="M84 612 q12 -8 24 0 q12 8 24 0 q12 -8 24 0" fill="none" stroke="#b06a26" stroke-width="3" stroke-linecap="round" />

    <!-- 柱身 -->
    <path d="M80 322 L160 322 L166 594 Q120 610 74 594 Z" fill="#a3231f" stroke="#3f140d" stroke-width="3.4" stroke-linejoin="round" />
    <path d="M92 340 Q88 470 90 586" fill="none" stroke="#e06a4b" stroke-width="10" stroke-linecap="round" opacity=".34" />
    <path d="M150 340 Q154 470 152 586" fill="none" stroke="#6d100d" stroke-width="10" stroke-linecap="round" opacity=".5" />
    <path d="M87 334 Q82 470 85 590" fill="none" stroke="#e5ad4d" stroke-width="3" stroke-linecap="round" opacity=".8" />
    <path d="M153 334 Q158 470 155 590" fill="none" stroke="#e5ad4d" stroke-width="3" stroke-linecap="round" opacity=".8" />

    <!-- 柱身金色云纹 -->
    <g fill="none" stroke="#f3d58d" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round">
      <path d="M120 390 c-13 0 -15 -16 -3 -16 c8 0 8 9 1 9" />
      <path d="M120 390 c13 0 15 -16 3 -16 c-8 0 -8 9 -1 9" />
      <path d="M96 396 q12 10 24 0 q12 -10 24 0" opacity=".8" />
      <path d="M120 476 c-15 0 -17 -18 -3 -18 c9 0 9 10 1 10" />
      <path d="M120 476 c15 0 17 -18 3 -18 c-9 0 -9 10 -1 10" />
      <path d="M94 482 q13 11 26 0 q13 -11 26 0" opacity=".8" />
      <path d="M120 552 c-11 0 -13 -14 -2 -14 c7 0 7 8 1 8" />
      <path d="M120 552 c11 0 13 -14 2 -14 c-7 0 -7 8 -1 8" />
    </g>
    <g fill="#f3d58d" opacity=".9">
      <path d="M120 422 l5 7 -5 7 -5 -7 z" />
      <path d="M120 508 l5 7 -5 7 -5 -7 z" />
      <path d="M120 574 l4 5 -4 5 -4 -5 z" />
    </g>

    <!-- 柱顶金箍与红流苏 -->
    <path d="M70 310 L66 344" stroke="#3f140d" stroke-width="3" stroke-linecap="round" />
    <path d="M70 310 L66 344" stroke="#f3d58d" stroke-width="1.6" stroke-linecap="round" />
    <path d="M170 310 L174 344" stroke="#3f140d" stroke-width="3" stroke-linecap="round" />
    <path d="M170 310 L174 344" stroke="#f3d58d" stroke-width="1.6" stroke-linecap="round" />
    <circle cx="65.5" cy="347" r="6" fill="#e5ad4d" stroke="#3f140d" stroke-width="2.4" />
    <circle cx="174.5" cy="347" r="6" fill="#e5ad4d" stroke="#3f140d" stroke-width="2.4" />
    <path d="M64 354 l-5 16 l6 2 l5 -16 z M176 354 l5 16 l-6 2 l-5 -16 z" fill="#d2342b" stroke="#3f140d" stroke-width="2" stroke-linejoin="round" />
    <rect x="58" y="294" width="124" height="32" rx="13" fill="#e5ad4d" stroke="#3f140d" stroke-width="3.4" />
    <rect x="66" y="300" width="108" height="7" rx="3.5" fill="#f9e7bd" opacity=".92" />
    <path d="M78 314 q10 -7 20 0 q10 7 20 0 q10 -7 20 0 q10 7 20 0" fill="none" stroke="#b06a26" stroke-width="3" stroke-linecap="round" />

    <!-- 卷角（右角由左角镜像） -->
    <g>
      <g>
        <path d="M88 156 C58 116 18 130 18 178 C18 220 58 240 80 214 C94 196 82 170 62 174 C48 177 46 196 60 202" fill="none" stroke="#3f140d" stroke-width="25" stroke-linecap="round" stroke-linejoin="round" />
        <path d="M88 156 C58 116 18 130 18 178 C18 220 58 240 80 214 C94 196 82 170 62 174 C48 177 46 196 60 202" fill="none" stroke="#e5ad4d" stroke-width="18" stroke-linecap="round" stroke-linejoin="round" />
        <path d="M82 151 C58 122 26 134 26 176" fill="none" stroke="#fbebc4" stroke-width="4" stroke-linecap="round" opacity=".75" />
        <path d="M24 188 C26 216 54 231 72 215" fill="none" stroke="#b06a26" stroke-width="2.6" stroke-linecap="round" opacity=".7" />
        <path d="M38 154 l5 9 M52 140 l2 10 M67 161 l-6 8" stroke="#b06a26" stroke-width="2.6" stroke-linecap="round" opacity=".65" />
      </g>
      <g transform="translate(240 0) scale(-1 1)">
        <path d="M88 156 C58 116 18 130 18 178 C18 220 58 240 80 214 C94 196 82 170 62 174 C48 177 46 196 60 202" fill="none" stroke="#3f140d" stroke-width="25" stroke-linecap="round" stroke-linejoin="round" />
        <path d="M88 156 C58 116 18 130 18 178 C18 220 58 240 80 214 C94 196 82 170 62 174 C48 177 46 196 60 202" fill="none" stroke="#e5ad4d" stroke-width="18" stroke-linecap="round" stroke-linejoin="round" />
        <path d="M82 151 C58 122 26 134 26 176" fill="none" stroke="#fbebc4" stroke-width="4" stroke-linecap="round" opacity=".75" />
        <path d="M24 188 C26 216 54 231 72 215" fill="none" stroke="#b06a26" stroke-width="2.6" stroke-linecap="round" opacity=".7" />
        <path d="M38 154 l5 9 M52 140 l2 10 M67 161 l-6 8" stroke="#b06a26" stroke-width="2.6" stroke-linecap="round" opacity=".65" />
      </g>
    </g>

    <!-- 耳朵 -->
    <ellipse cx="76" cy="201" rx="17" ry="9" fill="#fbe7c0" stroke="#3f140d" stroke-width="3" transform="rotate(-24 76 201)" />
    <ellipse cx="164" cy="201" rx="17" ry="9" fill="#fbe7c0" stroke="#3f140d" stroke-width="3" transform="rotate(24 164 201)" />
    <path d="M72 202 q6 2 11 -2 M168 202 q-6 2 -11 -2" fill="none" stroke="#c98d4a" stroke-width="2.2" stroke-linecap="round" />

    <!-- 头顶蓬松羊毛 -->
    <g fill="#fdf3db" stroke="#3f140d" stroke-width="3.2" stroke-linejoin="round">
      <circle cx="92" cy="170" r="18" />
      <circle cx="120" cy="156" r="22" />
      <circle cx="148" cy="170" r="18" />
    </g>
    <path d="M104 158 q8 -8 16 -2 M124 150 q8 -6 14 1" fill="none" stroke="#e0b274" stroke-width="2.4" stroke-linecap="round" opacity=".75" />

    <!-- 脸部 -->
    <ellipse cx="120" cy="206" rx="45" ry="42" fill="#fdf3db" stroke="#3f140d" stroke-width="3.4" />
    <ellipse cx="100" cy="197" rx="5.2" ry="6.4" fill="#3f140d" />
    <ellipse cx="140" cy="197" rx="5.2" ry="6.4" fill="#3f140d" />
    <circle cx="101.8" cy="194.8" r="1.9" fill="#fff8e8" />
    <circle cx="141.8" cy="194.8" r="1.9" fill="#fff8e8" />
    <path d="M93 186 q7 -4 14 0 M133 186 q7 -4 14 0" fill="none" stroke="#b07a3e" stroke-width="2.4" stroke-linecap="round" opacity=".7" />
    <ellipse cx="80" cy="216" rx="10" ry="6" fill="#e8866d" opacity=".55" />
    <ellipse cx="160" cy="216" rx="10" ry="6" fill="#e8866d" opacity=".55" />
    <!-- 鼻子与微笑 -->
    <path d="M112 214 q8 -6 16 0 q-2 8 -8 8 q-6 0 -8 -8 z" fill="#d58a6a" stroke="#3f140d" stroke-width="2.6" stroke-linejoin="round" />
    <path d="M120 222 q0 8 -9 9 M120 222 q0 8 9 9" fill="none" stroke="#3f140d" stroke-width="2.8" stroke-linecap="round" />
    <!-- 额头祥云金饰 -->
    <path d="M120 166 c-7 0 -9 -8 -2 -8 c4 0 4 5 1 5 c4 0 7 4 4 8" fill="none" stroke="#d18a35" stroke-width="2.8" stroke-linecap="round" />
    <path d="M120 166 c7 0 9 -8 2 -8 c-4 0 -4 5 -1 5 c-4 0 -7 4 -4 8" fill="none" stroke="#d18a35" stroke-width="2.8" stroke-linecap="round" />
    <!-- 小铃铛 -->
    <circle cx="120" cy="256" r="10" fill="#e5ad4d" stroke="#3f140d" stroke-width="3" />
    <path d="M114 257 q6 5 12 0" fill="none" stroke="#8c4c1c" stroke-width="2.4" stroke-linecap="round" />
    <circle cx="120" cy="249" r="2.4" fill="#f9e7bd" />

    <!-- 肩侧祥云 -->
    <g fill="#f3d58d" stroke="#3f140d" stroke-width="2.8" stroke-linejoin="round">
      <path d="M44 292 q-14 -2 -12 -12 q2 -9 12 -7 q1 -12 14 -12 q10 0 12 10 q12 -2 13 8 q1 10 -11 11 l-24 2 z" />
      <path d="M196 292 q14 -2 12 -12 q-2 -9 -12 -7 q-1 -12 -14 -12 q-10 0 -12 10 q-12 -2 -13 8 q-1 10 11 11 l24 2 z" />
    </g>
    <path d="M46 286 q8 0 8 -7 M188 285 q-8 0 -8 -7" fill="none" stroke="#b06a26" stroke-width="2.4" stroke-linecap="round" />

    <!-- 点缀星光 -->
    <g fill="#fbe4a8" opacity=".9">
      <path d="M28 238 l3 8 8 3 -8 3 -3 8 -3 -8 -8 -3 8 -3 z" />
      <path d="M212 236 l2.6 7 7 2.6 -7 2.6 -2.6 7 -2.6 -7 -7 -2.6 7 -2.6 z" />
      <path d="M194 100 l2 5.5 5.5 2 -5.5 2 -2 5.5 -2 -5.5 -5.5 -2 5.5 -2 z" opacity=".75" />
      <path d="M46 106 l2 5.5 5.5 2 -5.5 2 -2 5.5 -2 -5.5 -5.5 -2 5.5 -2 z" opacity=".75" />
    </g>
  </svg>
</template>

<style scoped>
.nyang-pillar-art {
  display: block;
  overflow: visible;
}
</style>
