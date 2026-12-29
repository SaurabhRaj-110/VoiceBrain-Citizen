export function Landscape() {
  return (
    <svg
      className="scene"
      viewBox="0 0 800 245"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <g id="tree">
          <path
            fill="#357862"
            d="M-15 0Q-42-7-29-38C-28-68-7-107 5-98Q23-83 23-58Q48 3 11 0Z"
          />
          <path
            stroke="#144a42"
            strokeWidth="3"
            fill="none"
            d="M0 32V-75M0-30L15-52M0-23L-19-41"
          />
        </g>
        <g id="pillar" fill="#f8edd0">
          <path d="M0 0h13v58H0z" />
          <path fill="#d9b986" d="M9 0h4v58H9z" />
          <path d="M-3 0h19v4H-3zM-2 55h17v5H-2z" />
        </g>
      </defs>
      <circle cx="695" cy="92" r="41" fill="#ffd68a" />
      <path
        fill="#fffdf4"
        d="M24 62q5-10 20-10q12-24 33-3q20-5 32 13M600 96q6-9 20-8q18-23 39-4q22-5 31 12"
      />
      <path
        d="M0 97Q66 106 154 151T376 221L800 245V83Q718 107 670 150T422 216L0 245"
        fill="#a9d6bb"
      />
      <path
        d="M0 155Q143 92 254 201Q413 270 604 175Q731 102 800 120V245H0"
        fill="#78b89f"
      />
      <path
        fill="#428e77"
        d="M0 173Q114 131 217 198Q370 277 567 199Q664 157 800 191V245H0"
      />
      <g transform="translate(593 122)">
        <path fill="#194c43" d="M0 0h126v59H0z" />
        <path fill="#e5c698" d="M-7 1l70-38 70 38z" />
        <path
          d="M-11 1l74-40 74 40"
          stroke="#224f43"
          strokeWidth="5"
          fill="none"
        />
        <path d="M12-5l51-27 51 27" fill="#ffefcf" />
        <circle cx="63" cy="-16" r="6" fill="#bc784a" />
        {[0, 28, 56, 84, 112].map((x) => (
          <use key={x} href="#pillar" x={x} />
        ))}
        <path
          d="M-6 2h138M-6 60h138M-13 66h152"
          stroke="#f7d99f"
          strokeWidth="6"
        />
      </g>
      <use href="#tree" transform="translate(137 157) scale(.62)" />
      <use href="#tree" transform="translate(48 166) scale(1.32)" />
      <use href="#tree" transform="translate(766 165) scale(.9)" />
      <path
        fill="#266958"
        d="M0 178q12-30 34-4q9-37 41-18q43-11 58 35q54-10 80 29l100 25H0M800 186q-38-32-62 0l-126 20-162 39h350"
      />
      <path
        d="M652 192Q546 193 570 209Q586 218 483 245H320Q421 229 516 216Q543 213 539 206Q519 186 652 192"
        fill="#fae6bd"
      />
      <path
        d="M145 72q7-4 13 4q5-12 14-10m-2 19q6-2 9 4q2-7 9-7M609 30q5-1 9 5q3-10 12-9"
        stroke="#205347"
        fill="none"
        strokeWidth="2.3"
        strokeLinecap="round"
      />
    </svg>
  );
}
