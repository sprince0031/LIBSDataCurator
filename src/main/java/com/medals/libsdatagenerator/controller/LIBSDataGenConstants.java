package com.medals.libsdatagenerator.controller;

/**
 * All constants used throughout the codebase.
 *
 * @author Siddharth Prince | 12/17/24 11:58
 */

public class LIBSDataGenConstants {

    /**
     * #### Selenium Constants ####
     */
    public static final String SELENIUM_WEB_DRIVER = "https://selenium.dev";

    /**
     * #### Cmdline  options ####
     */
    public static final String CMD_OPT_COMPOSITION_SHORT = "c";
    public static final String CMD_OPT_COMPOSITION_LONG = "composition";
    public static final String CMD_OPT_COMPOSITION_DESC = "Composition of the material in the format " +
            "\"Element1-Percentage1,Element2-Percentage2,...\". " +
            "Percentage can be a single value or a range in the format min:max. " +
            "Use # for the last element to auto-calculate to 100%." +
            "OR input a GUID from the URL of a material's datasheet from matweb.com";
    public static final String CMD_OPT_NUM_VARS_SHORT = "n";
    public static final String CMD_OPT_NUM_VARS_LONG = "num-vars";
    public static final String CMD_OPT_NUM_VARS_DESC = "Number of variations to generate.";
    public static final String CMD_OPT_MIN_WAVELENGTH_SHORT = "min";
    public static final String CMD_OPT_MIN_WAVELENGTH_LONG = "min-wavelength";
    public static final String CMD_OPT_MIN_WAVELENGTH_DESC = "Minimum wavelength(Nm). Default: 200 Nm";
    public static final String CMD_OPT_MAX_WAVELENGTH_SHORT = "max";
    public static final String CMD_OPT_MAX_WAVELENGTH_LONG = "max-wavelength";
    public static final String CMD_OPT_MAX_WAVELENGTH_DESC = "Maximum wavelength(Nm). Default: 800 Nm";
    public static final String CMD_OPT_ELECTRON_DENSITY_SHORT = "ne";
    public static final String CMD_OPT_ELECTRON_DENSITY_LONG = "electron-density";
    public static final String CMD_OPT_ELECTRON_DENSITY_DESC = "Electron density(cm^-3). Default: 1e17 cm^-3";
    public static final String CMD_OPT_PLASMA_TEMP_SHORT = "te";
    public static final String CMD_OPT_PLASMA_TEMP_LONG = "plasma-temperature";
    public static final String CMD_OPT_PLASMA_TEMP_DESC = "Plasma temperature(eV). Default: 1 eV";
    public static final String CMD_OPT_RESOLUTION_SHORT = "res";
    public static final String CMD_OPT_RESOLUTION_LONG = "resolution";
    public static final String CMD_OPT_RESOLUTION_DESC = "Wavelength resolution. Default: 1000";
    public static final String CMD_OPT_WAVELENGTH_UNIT_SHORT = "wu";
    public static final String CMD_OPT_WAVELENGTH_UNIT_LONG = "wavelength-unit";
    public static final String CMD_OPT_WAVELENGTH_UNIT_DESC = """
            Unit of wavelength. Options: \
            
            1 -> Angstrom\
            
            2 -> Nanometer (default)\
            
            3 -> Micrometer""";
    public static final String CMD_OPT_WAVELENGTH_CONDITION_SHORT = "wcon";
    public static final String CMD_OPT_WAVELENGTH_CONDITION_LONG = "wavelength-condition";
    public static final String CMD_OPT_WAVELENGTH_CONDITION_DESC = """
            Condition of measurement for wavelength. Options: \
            
            1 -> Vacuum (< 200 nm) Air (200 - 2000 nm) Vacuum (> 2000 nm) (default)\
            
            2 -> Vacuum (all wavelengths)""";
    public static final String CMD_OPT_MAX_ION_CHARGE_SHORT = "mic";
    public static final String CMD_OPT_MAX_ION_CHARGE_LONG = "max-ion-charge";
    public static final String CMD_OPT_MAX_ION_CHARGE_DESC = """
            Select maximum ion charge to be included. Options: \
            
            1 -> no limit\
            
            2 -> 2+ (default)\
            
            3 -> 3+\
            
            4 -> 4+""";
    public static final String CMD_OPT_MIN_RELATIVE_INTENSITY_SHORT = "mri";
    public static final String CMD_OPT_MIN_RELATIVE_INTENSITY_LONG = "min-relative-intensity";
    public static final String CMD_OPT_MIN_RELATIVE_INTENSITY_DESC = """
            Minimum relative intensity. Ref: https://physics.nist.gov/PhysRefData/ASD/Html/libshelp.html#ADVANCED_OPT\
            
            Options: \
            
            1 -> No limit (very slow)
            
            2 -> 0.1\
            
            3 -> 0.01 (default)\
            
            4 -> 0.001""";
    public static final String CMD_OPT_INTENSITY_SCALE_SHORT = "is";
    public static final String CMD_OPT_INTENSITY_SCALE_LONG = "intensity-scale";
    public static final String CMD_OPT_INTENSITY_SCALE_DESC = """
            Intensity scale. Ref: https://physics.nist.gov/PhysRefData/ASD/Html/libshelp.html#ADVANCED_OPT\
            
            Options: \
            
            1 -> Energy flux (default)\
            
            2 -> Photon flux""";
    public static final String CMD_OPT_OUTPUT_PATH_SHORT = "o";
    public static final String CMD_OPT_OUTPUT_PATH_LONG = "output";
    public static final String CMD_OPT_OUTPUT_PATH_DESC = "Path to save CSV file";
    public static final String CMD_OPT_COMP_VAR_SHORT = "v";
    public static final String CMD_OPT_COMP_VAR_LONG = "compvar";
    public static final String CMD_OPT_COMP_VAR_DESC = "Perform compositional variations to input composition " +
            "and save extensive data.";
    public static final String CMD_OPT_NO_APPEND_MODE_SHORT = "na";
    public static final String CMD_OPT_NO_APPEND_MODE_LONG = "no-append-mode";
    public static final String CMD_OPT_NO_APPEND_MODE_DESC = "Do not run utility in append mode where " +
            "existing master csv will be appended to and not overwritten. Append mode is the default setting.";
    public static final String CMD_OPT_FORCE_FETCH_SHORT = "ff";
    public static final String CMD_OPT_FORCE_FETCH_LONG = "force-fetch";
    public static final String CMD_OPT_FORCE_FETCH_DESC = "Will force re-downloading of individual spectrum data " +
            "for every composition even if data is available locally in the /data directory.";
    public static final String CMD_OPT_SCALE_COATING_SHORT = "dsc";
    public static final String CMD_OPT_SCALE_COATING_LONG = "dont-scale-coating";
    public static final String CMD_OPT_SCALE_COATING_DESC = "Will scale down all other elements in the composition rather " +
            "than subtracting the coating element percentage from the dominant element's percentage by default. Include flag to disable.";
    public static final String CMD_OPT_VAR_MODE_SHORT = "vm";
    public static final String CMD_OPT_VAR_MODE_LONG = "variation-mode";
    public static final String CMD_OPT_VAR_MODE_DESC = """
            Chooses the variation mode: \
            
            1 -> Compositional variations (default)\
            
            2 -> Plasma temperature variations""";
    public static final String CMD_OPT_RELATIVE_STD_DEVIATION_SHORT = "std";
    public static final String CMD_OPT_RELATIVE_STD_DEVIATION_LONG = "std-deviation";
    public static final String CMD_OPT_RELATIVE_STD_DEVIATION_DESC = "Relative std deviation " +
            "required for plasma temp sampling mode (mode 2) for Gaussian sampling of plasma temp values. Default: 0.05";
    public static final String CMD_OPT_OVERVIEW_GUID_SHORT = "og";
    public static final String CMD_OPT_OVERVIEW_GUID_LONG = "overview-guid";
    public static final String CMD_OPT_OVERVIEW_GUID_DESC = "Matweb GUID for the series overview datasheet. " +
            "Required for compositional variation mode (mode 1) to get series average compositions.";
    public static final String CMD_OPT_CLASS_TYPE_SHORT = "ct";
    public static final String CMD_OPT_CLASS_TYPE_LONG = "class-type";
    public static final String CMD_OPT_CLASS_TYPE_DESC = """
            Chooses the class label type for dataset generation: \
            
            1 -> Composition percentages (default) - multi-output regression with element weight percentages\
            
            2 -> Material grade name - multi-class classification with specific material grades (e.g., AISI 4140)\
            
            3 -> Material type - multi-class classification with broader material categories (e.g., Carbon steel)\
            """;
    public static final String CMD_OPT_SERIES_SHORT = "s";
    public static final String CMD_OPT_SERIES_LONG = "series";
    public static final String CMD_OPT_SERIES_DESC = "Specify a steel series key, a comma-separated list of series keys (e.g., 'key1,key2'), or no argument to process all series from the properties file.";
    public static final String CMD_OPT_GEN_STATS_SHORT = "gs";
    public static final String CMD_OPT_GEN_STATS_LONG = "gen-stats";
    public static final String CMD_OPT_GEN_STATS_DESC = "Generate and save statistics (mean, std dev) for the dataset.";
    public static final String CMD_OPT_SEED_SHORT = "sd";
    public static final String CMD_OPT_SEED_LONG = "seed";
    public static final String CMD_OPT_SEED_DESC = "Seed for the samplers to ensure reproducibility.";
    public static final String CMD_OPT_N_DECIMAL_PLACES_SHORT = "nd";
    public static final String CMD_OPT_N_DECIMAL_PLACES_LONG = "num-decimal-places";
    public static final String CMD_OPT_N_DECIMAL_PLACES_DESC = "Number of decimal places to round composition % values to.";
    public static final String DEFAULT_N_DECIMAL_PLACES = "3";
    public static final String CMD_OPT_DEBUG_MODE_SHORT = "d";
    public static final String CMD_OPT_DEBUG_MODE_LONG = "debug";
    public static final String CMD_OPT_DEBUG_MODE_DESC = "Run tool in debug mode to see selenium browser execution.";
    public static final String CMD_OPT_NO_INSTRUMENT_PROFILE_SHORT = "nip";
    public static final String CMD_OPT_NO_INSTRUMENT_PROFILE_LONG = "no-instrument-profile";
    public static final String CMD_OPT_NO_INSTRUMENT_PROFILE_DESC = """
    Do NOT use an instrument profile config (if available) in /conf. Default behaviour is to use it to preprocess fetched \
    NIST LIBS spectra according to the wavelength grid, intensity range and best n-zone fit. \
    Run the `calibrate` script to generate an instrument profile from measured spectra from your LIBS instrument. 
    """;
    public static final String CMD_OPT_MATERIAL_GRADE_NAME_SHORT = "mg";
    public static final String CMD_OPT_MATERIAL_GRADE_NAME_LONG = "material-grade";
    public static final String CMD_OPT_MATERIAL_GRADE_NAME_DESC = "Material grade name for label column if running in single composition mode (-c).";
    public static final String CMD_OPT_MATERIAL_TYPE_SHORT = "mt";
    public static final String CMD_OPT_MATERIAL_TYPE_LONG = "material-type";
    public static final String CMD_OPT_MATERIAL_TYPE_DESC = "Material type for label column if running in single composition mode (-c).";
    public static final String CMD_OPT_NO_TWO_ZONE_SHORT = "ntz";
    public static final String CMD_OPT_NO_TWO_ZONE_LONG = "no-two-zone";
    public static final String CMD_OPT_NO_TWO_ZONE_DESC = "Disable two-zone plasma parameter processing from instrument profile and directly use input Te, Ne.";
    public static final String CMD_OPT_NO_SPECTRAL_RESPONSE_SHORT = "nsr";
    public static final String CMD_OPT_NO_SPECTRAL_RESPONSE_LONG = "no-spectral-response";
    public static final String CMD_OPT_NO_SPECTRAL_RESPONSE_DESC = "Disable spectralResponse R(lambda) multiplication from instrument profile (ablation mode; keeps wavelength grid and scaleFactor).";
    public static final String CMD_OPT_NO_SELF_ABSORPTION_SHORT = "nsa";
    public static final String CMD_OPT_NO_SELF_ABSORPTION_LONG = "no-self-absorption";
    public static final String CMD_OPT_NO_SELF_ABSORPTION_DESC = "Force kAbsorption = 0 across all plasma zones to disable RTE self-absorption (ablation mode).";

    // Cmdline options for instrument profile calibration
    public static final String CMD_OPT_INPUT_SHORT = "i";
    public static final String CMD_OPT_INPUT_LONG = "input";
    public static final String CMD_OPT_INPUT_DESC = "Path to a sample LIBS measurement CSV file, or a directory containing measurement CSVs organised by material";
    public static final String CMD_OPT_MATERIAL_FAMILY_NAME_SHORT = "mf";
    public static final String CMD_OPT_MATERIAL_FAMILY_NAME_LONG = "material-family";
    public static final String CMD_OPT_MATERIAL_FAMILY_NAME_DESC = "Name of the family to which the material on which measurements are taken belong to"
        + " (use this option only if calibrating against single material family)";
    public static final String CMD_OPT_HOLDOUT_CSVS_SHORT = "hc";
    public static final String CMD_OPT_HOLDOUT_CSVS_LONG = "holdout-csvs";
    public static final String CMD_OPT_HOLDOUT_CSVS_DESC = "Number of spatial point CSV files to hold out for validation. Default: 1";

    public static final String CMD_OPT_INJECT_RESIDUALS_SHORT = "ir";
    public static final String CMD_OPT_INJECT_RESIDUALS_LONG = "inject-residuals";
    public static final String CMD_OPT_INJECT_RESIDUALS_DESC = "Inject tramp element residuals via Bernoulli trials during synthetic generation.";

    public static final String CMD_OPT_RESIDUALS_PROB_SHORT = "rp";
    public static final String CMD_OPT_RESIDUALS_PROB_LONG = "residuals-prob";
    public static final String CMD_OPT_RESIDUALS_PROB_DESC = "Probability of tramp element occurrence in Bernoulli trials. Default: 0.30";
    public static final String CMD_OPT_DELIMITER_SHORT = "dl";
    public static final String CMD_OPT_DELIMITER_LONG = "delimiter";
    public static final String CMD_OPT_DELIMITER_DESC = "Delimiter used in input CSV file";
    public static final String CMD_OPT_OUTPUT_SHORT = "o";
    public static final String CMD_OPT_OUTPUT_LONG = "output";
    public static final String CMD_OPT_OUTPUT_DESC = "Output path for the instrument profile JSON file (default: conf/instrument_profile.json)";
    public static final String CMD_OPT_NAME_SHORT = "in";
    public static final String CMD_OPT_NAME_LONG = "instrument-name";
    public static final String CMD_OPT_NAME_DESC = "Name or identifier for the instrument";
    public static final String CMD_OPT_PLASMA_ZONES_SHORT = "z";
    public static final String CMD_OPT_PLASMA_ZONES_LONG = "plasma-zones";
    public static final String CMD_OPT_PLASMA_ZONES_DESC = "Number of plasma zones to consider and combine";
    public static final String CMD_OPT_BASELINE_LAMBDA_SHORT = "bl";
    public static final String CMD_OPT_BASELINE_LAMBDA_LONG = "lambda";
    public static final String CMD_OPT_BASELINE_LAMBDA_DESC = "Baseline correction smoothness parameter (lambda). Default: 10000";
    public static final String CMD_OPT_BASELINE_P_SHORT = "bp";
    public static final String CMD_OPT_BASELINE_P_LONG = "p-value";
    public static final String CMD_OPT_BASELINE_P_DESC = "Baseline correction asymmetry parameter (p). Default: 0.001";
    public static final String CMD_OPT_BASELINE_ITER_SHORT = "bi";
    public static final String CMD_OPT_BASELINE_ITER_LONG = "max-iterations";
    public static final String CMD_OPT_BASELINE_ITER_DESC = "Baseline correction maximum iterations. Default: 10";
    public static final String CMD_OPT_DISABLE_BASELINE_CORRECTION_SHORT = "db";
    public static final String CMD_OPT_DISABLE_BASELINE_CORRECTION_LONG = "disable-baseline-correction";
    public static final String CMD_OPT_DISABLE_BASELINE_CORRECTION_DESC = "Disable baseline correction step if input reference spectra is already baseline corrected";
    public static final String CMD_OPT_HELP_SHORT = "h";
    public static final String CMD_OPT_HELP_LONG = "help";
    public static final String CMD_OPT_HELP_DESC = "Show this help message";

    /**
     * #### NIST LIBS Constants ####
     */
    public static final String NIST_LIBS_FORM_URL = "https://physics.nist.gov/PhysRefData/ASD/LIBS/libs-form.html";
    public static final String NIST_LIBS_DATA_DIR = "NIST LIBS";

    // Form URL String Components
    public static final String NIST_LIBS_QUERY_URL_BASE = "https://physics.nist.gov/cgi-bin/ASD/lines1.pl";
    public static final String NIST_LIBS_QUERY_PARAM_COMPOSITION = "composition";
    public static final String NIST_LIBS_QUERY_PARAM_MYTEXT = "mytext[]";
    public static final String NIST_LIBS_QUERY_PARAM_MYPERC = "myperc[]";
    public static final String NIST_LIBS_QUERY_PARAM_SPECTRA = "spectra";
    public static final String NIST_LIBS_QUERY_PARAM_LOW_W = "low_w";
    public static final String NIST_LIBS_QUERY_PARAM_LIMITS_TYPE = "limits_type";
    public static final String NIST_LIBS_QUERY_PARAM_UPP_W = "upp_w";
    public static final String NIST_LIBS_QUERY_PARAM_SHOW_AV = "show_av";
    public static final String NIST_LIBS_QUERY_PARAM_UNIT = "unit";
    public static final String NIST_LIBS_QUERY_PARAM_RESOLUTION = "resolution";
    public static final String NIST_LIBS_QUERY_PARAM_TEMP = "temp";
    public static final String NIST_LIBS_QUERY_PARAM_EDEN = "eden";
    public static final String NIST_LIBS_QUERY_PARAM_MAXCHARGE = "maxcharge";
    public static final String NIST_LIBS_QUERY_PARAM_MIN_REL_INT = "min_rel_int";
    public static final String NIST_LIBS_QUERY_PARAM_INT_SCALE = "int_scale";
    public static final String NIST_LIBS_QUERY_PARAM_LIBS = "libs";

    public static final String NIST_LIBS_GET_CSV_BUTTON_HTML_TEXT = "ViewDataCSV";

    // HTML element selectors for recalculation form
    public static final String NIST_LIBS_RECALC_RESOLUTION_INPUT_NAME = "resolution";
    public static final String NIST_LIBS_RECALC_TEMP_INPUT_NAME = "temp";
    public static final String NIST_LIBS_RECALC_EDEN_INPUT_NAME = "eden";
    public static final String NIST_LIBS_RECALC_BUTTON_NAME = "recalc";
    // For element percentage input field labels
    public static final String NIST_LIBS_RECALC_ELEMENT_INPUT_LABELS_XPATH = "//button[@name='recalc']/preceding::span[starts-with(@id, 'elem')]";
    // For element percentage input fields
    public static final String NIST_LIBS_RECALC_ELEMENT_INPUT_FIELDS_XPATH = "//button[@name='recalc']/preceding::input[starts-with(@id, 'perc')]";

    /**
     * #### Matweb Constants ####
     */
    public static final String MATWEB_HOME_URL = "https://www.matweb.com";
    public static final String MATWEB_DATASHEET_URL_BASE = "https://www.matweb.com/search/DataSheet.aspx";
    public static final String MATWEB_DATASHEET_PARAM_GUID = "MatGUID";
    public static final String MATWEB_OVERVIEW_DATASHEET_PAGE_TITLE_PREFIX = "Overview of materials for ";
    public static final String MATWEB_GUID_REGEX = "^[0-9a-fA-F]{32}$"; // Regex to check a 32 bit GUID string
    // Regex to extract average value from comments like "Average value: 0.300 % Grade Count:681"
    public static final String MATWEB_AVG_REGEX = "Average value:\\s*(\\d+(?:\\.\\d+)?)\\s*%?\\s*.*?Grade Count:\\s*(\\d+)";
    public static final String MATWEB_ALT_AVG_REGEX = "Average.*?:\\s*(\\d+(?:\\.\\d+)?).*?Count.*?:\\s*(\\d+)";
    public static final String MATWEB_DATASHEET_TABLE_CSS_SELECTOR = "table.tabledataformat";
    public static final String MATWEB_LOCAL_CACHE_FOLDER = "datasheets";

    /**
     * #### Archive.org Constants ####
     */
    public static final String ARCHIVE_API_BASE_URL = "https://web.archive.org/cdx/search/cdx";
    public static final String ARCHIVE_BASE_URL = "https://web.archive.org/web/";

    /**
     * #### Instrument Profile Calibration Constants ####
     */
    public static final String CALIBRATION_DIR = "calibration";
    public static final String CALIBRATION_REPORT_TEMPLATE_FILE = "calibration_report_template.ipynb";
    public static final String CALIBRATION_REPORT_MULTI_MATERIAL_TEMPLATE_FILE = "calibration_report_multi_material_template.ipynb";
    public static final String CALIBRATION_REPORT_OUTPUT_FILE = "calibration_report";
    public static final String INSTRUMENT_PROFILE_JSON_FILE = "instrument_profile.json";
    public static final String REFERENCE_COMPOSITIONS_DEFAULT_FILE = "reference_compositions.json";
    public static final String MATERIAL_NAME_CSV_SEPARATOR = "_LSA_";
    // Calibration report template placeholders (single-material)
    public static final String INSTRUMENT_NAME = "<INSTRUMENT_NAME>";
    public static final String MATERIAL_FAMILY = "<MATERIAL_FAMILY>";
    public static final String RSQUARE_SCORE = "<RSQUARE_SCORE>";
    public static final String RMSE = "<RMSE>";
    public static final String INPUT_CSV_PATH = "<INPUT_CSV_PATH>";
    public static final String ZONES_CSV_PATH = "<ZONES_CSV_PATH>";
    public static final String LAMBDA = "<LAMBDA>";
    public static final String P = "<P>";
    public static final String MAX_ITERATIONS = "<MAX_ITERATIONS>";
    // Calibration report template placeholders (multi-material / directory mode)
    public static final String AVERAGED_ZONES_CSV_PATH = "<AVERAGED_ZONES_CSV_PATH>";
    public static final String NUM_MATERIALS_PROCESSED = "<NUM_MATERIALS_PROCESSED>";
    public static final String MATERIAL_NAMES_LIST = "<MATERIAL_NAMES_LIST>";
    public static final String PER_MATERIAL_ZONES_CSV_DIR = "<PER_MATERIAL_ZONES_CSV_DIR>";

    /**
     * #### Miscellaneous Constants ####
     */
    public static final String MASTER_DATASET_FILENAME = "master_dataset.csv";
    public static final String INPUT_COMPOSITION_STRING_REGEX = "^[A-Za-z]{1,2}-(?:(?:100(?:\\.0{1,5})?|[0-9]{1,2}(?:\\.\\d{1,5})?)(?::(?:100(?:\\.0{1,5})?|[0-9]{1,2}(?:\\.\\d{1,5})?))?|#)%?(?:,[A-Za-z]{1,2}-(?:(?:100(?:\\.0{1,5})?|[0-9]{1,2}(?:\\.\\d{1,5})?)(?::(?:100(?:\\.0{1,5})?|[0-9]{1,2}(?:\\.\\d{1,5})?))?|#)%?)*$";
    public static final String COATED_SERIES_KEY_PATTERN = "([A-Za-z]+)-([0-9]+(?:\\.[0-9]+)?)\\.coated\\.(.*?)";
    public static final String DIRECT_ENTRY = "Direct-entry"; // Used to mark MatGUID series list entry via -c option
    public static final String CSV_HEADER_MATERIAL_GRADE_NAME = "material_grade_name"; // Multi-class target column name
    public static final String CSV_HEADER_MATERIAL_TYPE = "material_type"; // Super class target column name
    public static final String REMAINDER_ELEMENT_IDX = "remainderElementIndex"; // Used in element list generation.
    public static final String ELEMENTS_LIST = "elementsList"; // Used in element list generation.
    public static final String SPECTRAL_DATA_MAP_KEY_SPECTRA = "spectrum";
    public static final String SPECTRAL_DATA_MAP_KEY_COMPOSITIONS = "compositions";
    public static final String SPECTRAL_DATA_MAP_KEY_WAVELENGTHS = "wavelengths";
    public static final String MATERIALS_CATALOGUE_FILE_NAME = "materials_catalogue.properties";
    public static final String DATASET_STATISTICS_FILE_NAME = "dataset_stats.json";
    public static final String SYNTH_GEN_FLOW = "synth-gen-flow";

    public static final String[] STD_ELEMENT_LIST = {
            "C", "Si", "Mn", "P", "S", "Cr", "Mo", "Ni", "Fe", "Cu", "Al", "V",
            "Ti", "Nb", "Co", "W", "Sn", "Pb", "B", "As", "Zr", "Bi", "Cd",
            "Se", "Zn"//, "N"
    };

}
