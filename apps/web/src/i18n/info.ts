// About, privacy and terms pages. English is the source; the other languages are drafts that
// have not been professionally reviewed, like the rest of the interface.
// These pages describe what the code does today. They are not reviewed legal documents.
import type { Locale } from "./index";

export type InfoSection = { heading: string; body: string[] };
export type InfoPage = { title: string; intro: string; sections: InfoSection[] };
export type InfoContent = {
  links: { about: string; privacy: string; terms: string; source: string; label: string };
  updated: string;
  error: { title: string; body: string; retry: string; home: string };
  about: InfoPage;
  privacy: InfoPage;
  terms: InfoPage;
};

export const INFO_UPDATED = "2026-12-07";
export const SOURCE_URL = "https://github.com/om-kota09/OpenAid";

const en: InfoContent = {
  links: { about: "About", privacy: "Privacy", terms: "Terms of use", source: "Source code", label: "About OpenAid" },
  updated: "Last updated",
  error: {
    title: "Something went wrong",
    body: "This page could not load. Your search words and plan are still in this tab. Please try again.",
    retry: "Try again",
    home: "Go to the home page",
  },
  about: {
    title: "About OpenAid",
    intro:
      "OpenAid helps immigrants and newcomers in the Chicago area find legal help, health care, jobs, English classes, housing, food, public benefits and safety services, and check whether a service fits before they call.",
    sections: [
      {
        heading: "Where it works",
        body: [
          "Cook, DuPage, Kane and Will counties in Illinois, plus statewide and national services that say they serve people here.",
        ],
      },
      {
        heading: "Where the listings come from",
        body: [
          "Each listing is written from the provider's own public web pages. It shows the date it was checked and links to the page it came from, so you can read the original.",
          "OpenAid has not contacted the providers, and no one outside the project has reviewed the listings yet. Details change: always confirm hours, costs and eligibility with the provider.",
          "When a provider does not say something, such as the cost or the languages its staff speak, OpenAid shows it as unknown instead of guessing.",
        ],
      },
      {
        heading: "What OpenAid does not do",
        body: [
          "It does not give legal or medical advice and does not decide whether you qualify for anything. It never asks about immigration status.",
          "Listing a service is not a recommendation.",
        ],
      },
      {
        heading: "Languages",
        body: [
          "The site is available in English, Spanish, French and Arabic. The Spanish, French and Arabic text is a draft that has not been professionally reviewed. Listings are shown in the language the provider published them in.",
        ],
      },
      {
        heading: "Open source",
        body: [
          'OpenAid\'s code is public on GitHub. You can report a wrong listing with the "Report a problem with this listing" form on any listing page.',
        ],
      },
    ],
  },
  privacy: {
    title: "Privacy",
    intro:
      "You can use OpenAid without an account and without telling it who you are. This page explains what the site keeps and what it sends elsewhere.",
    sections: [
      {
        heading: "Searching and browsing",
        body: [
          "The words you search for are sent to OpenAid's server to run the search. They are not saved or written to logs, and they are not put in the page address.",
          'Your browser keeps your last search and your plan in this tab only, so you can go back to them. They are removed when you close the tab or press "Clear this session".',
          "The \"Quick exit\" button at the top of every page leaves OpenAid at once for a weather page and clears your search and plan from this tab. It cannot clear your browser's history; you can do that in your browser's settings.",
          "One cookie remembers the language you chose. It holds nothing else.",
        ],
      },
      {
        heading: "Ask a question",
        body: [
          "Your question is used to find matching listings and is not saved.",
          "When the Ask page says so, your question and the matching listing text are sent to an outside AI service to write the answer. The page names that service. Do not include names, case numbers or other personal details.",
        ],
      },
      {
        heading: "Accounts (optional)",
        body: [
          "If you sign in, you get an email link from our sign-in provider, Supabase, which keeps your email address. OpenAid keeps an account number, the services you save, your checklist steps and any private notes you write.",
          "Notes are never written to logs. From your account page you can download everything OpenAid holds about you, or delete it.",
        ],
      },
      {
        heading: "Reporting a problem with a listing",
        body: [
          "The message you write is stored so editors can fix the listing. Please do not include personal details.",
        ],
      },
      {
        heading: "Limits on misuse",
        body: [
          "To stop abuse, the server counts requests per network address. The address is first turned into a scrambled code (a salted hash), and the counts are deleted after a short time.",
          "The service that hosts OpenAid keeps standard technical logs, such as network address, the page requested and the time, for security and troubleshooting.",
        ],
      },
      {
        heading: "Maps",
        body: [
          'Office maps load images from OpenStreetMap only after you press "Show offices on a map". OpenStreetMap then sees your network address, as with any website you visit.',
        ],
      },
      {
        heading: "What OpenAid does not do",
        body: ["No advertising, no analytics or tracking tools, and no selling or sharing of your information."],
      },
    ],
  },
  terms: {
    title: "Terms of use",
    intro: "By using OpenAid you agree to these terms.",
    sections: [
      {
        heading: "Information only",
        body: [
          "OpenAid lists services so you can find help. It is not legal, medical or financial advice, and it does not decide whether you qualify for a service.",
          "Listings can be out of date or wrong. Confirm details with the provider before you go, and do not rely on OpenAid in an emergency: call 911.",
        ],
      },
      {
        heading: "Providers",
        body: [
          "OpenAid is not run by, and is not endorsed by, the organizations it lists. Each provider decides who it serves.",
        ],
      },
      {
        heading: "Using the site fairly",
        body: [
          "Do not try to break the site, get around its limits or collect its content in bulk with automated tools. The code is public if you want to run your own copy.",
        ],
      },
      {
        heading: "No warranty",
        body: [
          "OpenAid is free and is provided as it is, without any promise that it is complete, correct or always available.",
        ],
      },
    ],
  },
};

const es: InfoContent = {
  links: {
    about: "Acerca de",
    privacy: "Privacidad",
    terms: "Condiciones de uso",
    source: "Código fuente",
    label: "Acerca de OpenAid",
  },
  updated: "Última actualización",
  error: {
    title: "Algo salió mal",
    body: "No se pudo cargar esta página. Sus palabras de búsqueda y su plan siguen en esta pestaña. Intente de nuevo.",
    retry: "Intentar de nuevo",
    home: "Ir a la página principal",
  },
  about: {
    title: "Acerca de OpenAid",
    intro:
      "OpenAid ayuda a inmigrantes y recién llegados en el área de Chicago a encontrar ayuda legal, atención médica, empleo, clases de inglés, vivienda, comida, beneficios públicos y servicios de seguridad, y a saber si un servicio le sirve antes de llamar.",
    sections: [
      {
        heading: "Dónde funciona",
        body: [
          "En los condados de Cook, DuPage, Kane y Will en Illinois, además de servicios estatales y nacionales que dicen atender a personas de aquí.",
        ],
      },
      {
        heading: "De dónde vienen los listados",
        body: [
          "Cada listado se escribe a partir de las páginas web públicas del propio proveedor. Muestra la fecha en que se revisó y un enlace a la página de origen, para que pueda leer el original.",
          "OpenAid no se ha comunicado con los proveedores y nadie fuera del proyecto ha revisado los listados todavía. Los datos cambian: confirme siempre el horario, el costo y los requisitos con el proveedor.",
          "Cuando un proveedor no dice algo, como el costo o los idiomas de su personal, OpenAid lo muestra como desconocido en vez de adivinar.",
        ],
      },
      {
        heading: "Lo que OpenAid no hace",
        body: [
          "No da consejos legales ni médicos y no decide si usted califica para algo. Nunca pregunta por su estatus migratorio.",
          "Que un servicio aparezca aquí no es una recomendación.",
        ],
      },
      {
        heading: "Idiomas",
        body: [
          "El sitio está en inglés, español, francés y árabe. El texto en español, francés y árabe es un borrador sin revisión profesional. Los listados se muestran en el idioma en que el proveedor los publicó.",
        ],
      },
      {
        heading: "Código abierto",
        body: [
          'El código de OpenAid es público en GitHub. Puede avisar de un listado incorrecto con el formulario "Reportar un problema con este servicio" en cualquier listado.',
        ],
      },
    ],
  },
  privacy: {
    title: "Privacidad",
    intro:
      "Puede usar OpenAid sin cuenta y sin decir quién es. Esta página explica qué guarda el sitio y qué envía a otros.",
    sections: [
      {
        heading: "Buscar y navegar",
        body: [
          "Las palabras que busca se envían al servidor de OpenAid para hacer la búsqueda. No se guardan ni se escriben en registros, y no aparecen en la dirección de la página.",
          'Su navegador guarda su última búsqueda y su plan solo en esta pestaña, para que pueda volver a ellos. Se borran al cerrar la pestaña o al pulsar "Borrar esta sesión".',
          'El botón "Salida rápida", arriba en cada página, sale de OpenAid de inmediato hacia una página del tiempo y borra su búsqueda y su plan de esta pestaña. No puede borrar el historial del navegador; puede hacerlo en la configuración del navegador.',
          "Una cookie recuerda el idioma que eligió. No guarda nada más.",
        ],
      },
      {
        heading: "Hacer una pregunta",
        body: [
          "Su pregunta se usa para encontrar listados y no se guarda.",
          "Cuando la página de preguntas lo indica, su pregunta y el texto de los listados se envían a un servicio de inteligencia artificial externo para escribir la respuesta. La página nombra ese servicio. No incluya nombres, números de caso ni otros datos personales.",
        ],
      },
      {
        heading: "Cuentas (opcionales)",
        body: [
          "Si inicia sesión, recibe un enlace por correo de nuestro proveedor de acceso, Supabase, que guarda su correo electrónico. OpenAid guarda un número de cuenta, los servicios que guarda, los pasos de su lista y las notas privadas que escriba.",
          "Las notas nunca se escriben en registros. Desde la página de su cuenta puede descargar todo lo que OpenAid tiene sobre usted, o borrarlo.",
        ],
      },
      {
        heading: "Reportar un problema con un listado",
        body: [
          "El mensaje que escribe se guarda para que los editores corrijan el listado. Por favor, no incluya datos personales.",
        ],
      },
      {
        heading: "Límites contra el abuso",
        body: [
          "Para evitar abusos, el servidor cuenta las solicitudes por dirección de red. Primero la dirección se convierte en un código cifrado (un hash con sal), y los conteos se borran al poco tiempo.",
          "El servicio que aloja OpenAid guarda registros técnicos normales, como la dirección de red, la página pedida y la hora, por seguridad y para resolver problemas.",
        ],
      },
      {
        heading: "Mapas",
        body: [
          'Los mapas de oficinas cargan imágenes de OpenStreetMap solo después de pulsar "Ver las oficinas en un mapa". Entonces OpenStreetMap ve su dirección de red, como cualquier sitio web que visite.',
        ],
      },
      {
        heading: "Lo que OpenAid no hace",
        body: [
          "No hay publicidad, ni herramientas de análisis o rastreo, y no vendemos ni compartimos su información.",
        ],
      },
    ],
  },
  terms: {
    title: "Condiciones de uso",
    intro: "Al usar OpenAid, usted acepta estas condiciones.",
    sections: [
      {
        heading: "Solo información",
        body: [
          "OpenAid muestra servicios para que encuentre ayuda. No es asesoría legal, médica ni financiera, y no decide si usted califica para un servicio.",
          "Los listados pueden estar desactualizados o tener errores. Confirme los datos con el proveedor antes de ir y no dependa de OpenAid en una emergencia: llame al 911.",
        ],
      },
      {
        heading: "Proveedores",
        body: [
          "OpenAid no está dirigido ni respaldado por las organizaciones que muestra. Cada proveedor decide a quién atiende.",
        ],
      },
      {
        heading: "Uso justo del sitio",
        body: [
          "No intente dañar el sitio, saltarse sus límites ni copiar su contenido en masa con herramientas automáticas. El código es público si quiere tener su propia copia.",
        ],
      },
      {
        heading: "Sin garantía",
        body: [
          "OpenAid es gratuito y se ofrece tal como está, sin promesa de que sea completo, correcto o esté siempre disponible.",
        ],
      },
    ],
  },
};

const fr: InfoContent = {
  links: {
    about: "À propos",
    privacy: "Confidentialité",
    terms: "Conditions d'utilisation",
    source: "Code source",
    label: "À propos d'OpenAid",
  },
  updated: "Dernière mise à jour",
  error: {
    title: "Un problème est survenu",
    body: "Cette page n'a pas pu se charger. Vos mots de recherche et votre plan sont toujours dans cet onglet. Veuillez réessayer.",
    retry: "Réessayer",
    home: "Aller à la page d'accueil",
  },
  about: {
    title: "À propos d'OpenAid",
    intro:
      "OpenAid aide les immigrants et les nouveaux arrivants de la région de Chicago à trouver de l'aide juridique, des soins de santé, un emploi, des cours d'anglais, un logement, de la nourriture, des aides publiques et des services de sécurité, et à vérifier qu'un service leur convient avant d'appeler.",
    sections: [
      {
        heading: "Où le site fonctionne",
        body: [
          "Dans les comtés de Cook, DuPage, Kane et Will, en Illinois, ainsi que pour les services de l'État ou nationaux qui disent servir les habitants d'ici.",
        ],
      },
      {
        heading: "D'où viennent les fiches",
        body: [
          "Chaque fiche est rédigée à partir des pages web publiques du prestataire. Elle indique la date de vérification et renvoie à la page d'origine, pour que vous puissiez lire l'original.",
          "OpenAid n'a pas contacté les prestataires, et personne en dehors du projet n'a encore relu les fiches. Les informations changent : vérifiez toujours les horaires, les coûts et les conditions auprès du prestataire.",
          "Quand un prestataire ne précise pas une information, comme le coût ou les langues parlées par son personnel, OpenAid l'indique comme inconnue au lieu de deviner.",
        ],
      },
      {
        heading: "Ce qu'OpenAid ne fait pas",
        body: [
          "Il ne donne pas de conseil juridique ou médical et ne décide pas si vous avez droit à quelque chose. Il ne pose jamais de question sur votre statut migratoire.",
          "La présence d'un service sur le site n'est pas une recommandation.",
        ],
      },
      {
        heading: "Langues",
        body: [
          "Le site existe en anglais, espagnol, français et arabe. Les textes en espagnol, français et arabe sont des brouillons qui n'ont pas été relus par des professionnels. Les fiches sont affichées dans la langue dans laquelle le prestataire les a publiées.",
        ],
      },
      {
        heading: "Code ouvert",
        body: [
          "Le code d'OpenAid est public sur GitHub. Vous pouvez signaler une fiche erronée avec le formulaire « Signaler un problème avec cette fiche » de chaque fiche.",
        ],
      },
    ],
  },
  privacy: {
    title: "Confidentialité",
    intro:
      "Vous pouvez utiliser OpenAid sans compte et sans dire qui vous êtes. Cette page explique ce que le site conserve et ce qu'il envoie ailleurs.",
    sections: [
      {
        heading: "Recherche et navigation",
        body: [
          "Les mots que vous recherchez sont envoyés au serveur d'OpenAid pour faire la recherche. Ils ne sont ni enregistrés ni écrits dans des journaux, et n'apparaissent pas dans l'adresse de la page.",
          "Votre navigateur garde votre dernière recherche et votre plan dans cet onglet seulement, pour que vous puissiez y revenir. Ils sont effacés quand vous fermez l'onglet ou appuyez sur « Effacer cette session ».",
          "Le bouton « Sortie rapide », en haut de chaque page, quitte OpenAid immédiatement pour une page météo et efface votre recherche et votre plan de cet onglet. Il ne peut pas effacer l'historique du navigateur ; vous pouvez le faire dans les réglages du navigateur.",
          "Un cookie retient la langue choisie. Il ne contient rien d'autre.",
        ],
      },
      {
        heading: "Poser une question",
        body: [
          "Votre question sert à trouver les fiches correspondantes et n'est pas enregistrée.",
          "Quand la page Questions l'indique, votre question et le texte des fiches correspondantes sont envoyés à un service d'intelligence artificielle extérieur pour rédiger la réponse. La page nomme ce service. N'indiquez pas de noms, de numéros de dossier ni d'autres informations personnelles.",
        ],
      },
      {
        heading: "Comptes (facultatifs)",
        body: [
          "Si vous vous connectez, vous recevez un lien par e-mail de notre fournisseur de connexion, Supabase, qui conserve votre adresse e-mail. OpenAid conserve un numéro de compte, les services enregistrés, les étapes de votre liste et les notes privées que vous écrivez.",
          "Les notes ne sont jamais écrites dans des journaux. Depuis la page de votre compte, vous pouvez télécharger tout ce qu'OpenAid conserve sur vous, ou le supprimer.",
        ],
      },
      {
        heading: "Signaler un problème sur une fiche",
        body: [
          "Le message que vous écrivez est conservé pour que les éditeurs corrigent la fiche. N'y mettez pas d'informations personnelles.",
        ],
      },
      {
        heading: "Limites contre les abus",
        body: [
          "Pour éviter les abus, le serveur compte les requêtes par adresse réseau. L'adresse est d'abord transformée en un code brouillé (un hachage salé), et les compteurs sont supprimés peu après.",
          "Le service qui héberge OpenAid conserve des journaux techniques habituels, comme l'adresse réseau, la page demandée et l'heure, pour la sécurité et le dépannage.",
        ],
      },
      {
        heading: "Cartes",
        body: [
          "Les cartes des bureaux chargent des images d'OpenStreetMap seulement après que vous avez appuyé sur « Voir les bureaux sur une carte ». OpenStreetMap voit alors votre adresse réseau, comme tout site que vous visitez.",
        ],
      },
      {
        heading: "Ce qu'OpenAid ne fait pas",
        body: [
          "Pas de publicité, pas d'outils d'analyse ou de pistage, et aucune vente ni aucun partage de vos informations.",
        ],
      },
    ],
  },
  terms: {
    title: "Conditions d'utilisation",
    intro: "En utilisant OpenAid, vous acceptez ces conditions.",
    sections: [
      {
        heading: "Information seulement",
        body: [
          "OpenAid présente des services pour vous aider à trouver de l'aide. Ce n'est pas un conseil juridique, médical ou financier, et il ne décide pas si vous avez droit à un service.",
          "Les fiches peuvent être dépassées ou erronées. Vérifiez auprès du prestataire avant de vous déplacer et ne comptez pas sur OpenAid en cas d'urgence : appelez le 911.",
        ],
      },
      {
        heading: "Prestataires",
        body: [
          "OpenAid n'est ni géré ni approuvé par les organisations qu'il présente. Chaque prestataire décide qui il sert.",
        ],
      },
      {
        heading: "Utilisation loyale",
        body: [
          "N'essayez pas de perturber le site, de contourner ses limites ou d'en copier le contenu en masse avec des outils automatiques. Le code est public si vous voulez faire fonctionner votre propre copie.",
        ],
      },
      {
        heading: "Aucune garantie",
        body: [
          "OpenAid est gratuit et fourni tel quel, sans promesse qu'il soit complet, exact ou toujours disponible.",
        ],
      },
    ],
  },
};

const ar: InfoContent = {
  links: {
    about: "عن الموقع",
    privacy: "الخصوصية",
    terms: "شروط الاستخدام",
    source: "الشيفرة المصدرية",
    label: "عن OpenAid",
  },
  updated: "آخر تحديث",
  error: {
    title: "حدث خطأ",
    body: "تعذّر تحميل هذه الصفحة. كلمات بحثك وخطتك ما زالت في هذه النافذة. حاول مرة أخرى.",
    retry: "حاول مرة أخرى",
    home: "الذهاب إلى الصفحة الرئيسية",
  },
  about: {
    title: "عن OpenAid",
    intro:
      "يساعد OpenAid المهاجرين والقادمين الجدد في منطقة شيكاغو على إيجاد المساعدة القانونية والرعاية الصحية والعمل ودروس اللغة الإنجليزية والسكن والطعام والمساعدات الحكومية وخدمات الأمان، والتأكد من أن الخدمة مناسبة لهم قبل الاتصال.",
    sections: [
      {
        heading: "أين يعمل",
        body: [
          "في مقاطعات كوك ودوبيج وكين وويل في ولاية إلينوي، إضافة إلى الخدمات على مستوى الولاية أو البلاد التي تقول إنها تخدم سكان المنطقة.",
        ],
      },
      {
        heading: "من أين تأتي معلومات الخدمات",
        body: [
          "تُكتب كل صفحة خدمة من صفحات الإنترنت العامة الخاصة بالجهة المقدمة. وتعرض تاريخ التحقق ورابطًا إلى الصفحة الأصلية لتقرأها بنفسك.",
          "لم يتواصل OpenAid مع الجهات المقدمة، ولم يراجع أحد من خارج المشروع هذه المعلومات بعد. المعلومات تتغير، فتأكد دائمًا من المواعيد والتكلفة والشروط مع الجهة المقدمة.",
          "عندما لا تذكر الجهة معلومة ما، مثل التكلفة أو اللغات التي يتحدثها موظفوها، يعرضها OpenAid على أنها غير معروفة بدلًا من التخمين.",
        ],
      },
      {
        heading: "ما لا يفعله OpenAid",
        body: [
          "لا يقدم نصائح قانونية أو طبية، ولا يقرر إن كنت مؤهلًا لأي شيء. ولا يسأل أبدًا عن وضع الهجرة.",
          "ظهور خدمة في الموقع ليس توصية بها.",
        ],
      },
      {
        heading: "اللغات",
        body: [
          "الموقع متاح بالإنجليزية والإسبانية والفرنسية والعربية. النصوص الإسبانية والفرنسية والعربية مسودات لم يراجعها مترجمون محترفون. وتُعرض معلومات الخدمات باللغة التي نشرتها بها الجهة المقدمة.",
        ],
      },
      {
        heading: "شيفرة مفتوحة",
        body: [
          "شيفرة OpenAid منشورة على GitHub. ويمكنك الإبلاغ عن معلومات خاطئة من خلال نموذج «الإبلاغ عن مشكلة في هذه الخدمة» في صفحة أي خدمة.",
        ],
      },
    ],
  },
  privacy: {
    title: "الخصوصية",
    intro:
      "يمكنك استخدام OpenAid دون حساب ودون أن تخبره من أنت. توضح هذه الصفحة ما يحتفظ به الموقع وما يرسله إلى جهات أخرى.",
    sections: [
      {
        heading: "البحث والتصفح",
        body: [
          "تُرسل الكلمات التي تبحث عنها إلى خادم OpenAid لإجراء البحث. ولا تُحفظ ولا تُكتب في السجلات، ولا تظهر في عنوان الصفحة.",
          "يحتفظ متصفحك بآخر بحث وبخطتك في هذه النافذة فقط لتعود إليهما. ويُحذفان عند إغلاق النافذة أو الضغط على «مسح هذه الجلسة».",
          "زر «خروج سريع» في أعلى كل صفحة يغادر OpenAid فورًا إلى صفحة للطقس، ويمسح بحثك وخطتك من هذه النافذة. لا يستطيع مسح سجل المتصفح، ويمكنك مسحه من إعدادات المتصفح.",
          "ملف تعريف ارتباط (كوكي) واحد يتذكر اللغة التي اخترتها، ولا يحتوي على أي شيء آخر.",
        ],
      },
      {
        heading: "طرح سؤال",
        body: [
          "يُستخدم سؤالك لإيجاد الخدمات المناسبة ولا يُحفظ.",
          "عندما تذكر صفحة الأسئلة ذلك، يُرسل سؤالك ونص الخدمات المطابقة إلى خدمة ذكاء اصطناعي خارجية لكتابة الإجابة، وتذكر الصفحة اسم هذه الخدمة. لا تكتب أسماء أو أرقام قضايا أو أي معلومات شخصية أخرى.",
        ],
      },
      {
        heading: "الحسابات (اختيارية)",
        body: [
          "إذا سجلت الدخول، يصلك رابط بالبريد الإلكتروني من مزود تسجيل الدخول لدينا، Supabase، الذي يحتفظ بعنوان بريدك. ويحتفظ OpenAid برقم الحساب والخدمات التي تحفظها وخطوات قائمتك والملاحظات الخاصة التي تكتبها.",
          "لا تُكتب الملاحظات في السجلات أبدًا. ومن صفحة حسابك يمكنك تنزيل كل ما يحتفظ به OpenAid عنك أو حذفه.",
        ],
      },
      {
        heading: "الإبلاغ عن مشكلة في صفحة خدمة",
        body: ["تُحفظ الرسالة التي تكتبها ليصحح المحررون المعلومات. يُرجى عدم كتابة معلومات شخصية."],
      },
      {
        heading: "الحد من إساءة الاستخدام",
        body: [
          "لمنع إساءة الاستخدام، يعدّ الخادم الطلبات لكل عنوان شبكة. ويُحوَّل العنوان أولًا إلى رمز مشفّر (تجزئة مملّحة)، وتُحذف الأعداد بعد وقت قصير.",
          "تحتفظ الخدمة التي تستضيف OpenAid بسجلات تقنية عادية، مثل عنوان الشبكة والصفحة المطلوبة والوقت، لأغراض الأمان وحل المشكلات.",
        ],
      },
      {
        heading: "الخرائط",
        body: [
          "تحمّل خرائط المكاتب صورًا من OpenStreetMap فقط بعد الضغط على «عرض المكاتب على الخريطة». وعندها يرى OpenStreetMap عنوان شبكتك، كما هو الحال مع أي موقع تزوره.",
        ],
      },
      {
        heading: "ما لا يفعله OpenAid",
        body: ["لا إعلانات، ولا أدوات تحليل أو تتبع، ولا بيع أو مشاركة لمعلوماتك."],
      },
    ],
  },
  terms: {
    title: "شروط الاستخدام",
    intro: "باستخدامك OpenAid فإنك توافق على هذه الشروط.",
    sections: [
      {
        heading: "معلومات فقط",
        body: [
          "يعرض OpenAid الخدمات لتساعدك على إيجاد المساعدة. وهو ليس نصيحة قانونية أو طبية أو مالية، ولا يقرر إن كنت مؤهلًا لخدمة ما.",
          "قد تكون المعلومات قديمة أو خاطئة. تأكد من التفاصيل مع الجهة المقدمة قبل الذهاب، ولا تعتمد على OpenAid في حالات الطوارئ: اتصل بالرقم 911.",
        ],
      },
      {
        heading: "الجهات المقدمة",
        body: ["لا تدير الجهات المعروضة OpenAid ولا تؤيده. وكل جهة تقرر من تخدم."],
      },
      {
        heading: "الاستخدام العادل",
        body: [
          "لا تحاول تعطيل الموقع أو تجاوز حدوده أو نسخ محتواه بكميات كبيرة بأدوات آلية. الشيفرة منشورة إذا أردت تشغيل نسختك الخاصة.",
        ],
      },
      {
        heading: "دون ضمان",
        body: ["OpenAid مجاني ويُقدَّم كما هو، دون أي وعد بأنه كامل أو صحيح أو متاح دائمًا."],
      },
    ],
  },
};

const content: Record<Locale, InfoContent> = { en, es, fr, ar };

export function getInfo(locale: Locale): InfoContent {
  return content[locale];
}
