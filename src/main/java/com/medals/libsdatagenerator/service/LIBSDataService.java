package com.medals.libsdatagenerator.service;

import com.medals.libsdatagenerator.controller.LIBSDataGenConstants;
import com.medals.libsdatagenerator.model.*;
import com.medals.libsdatagenerator.model.matweb.MaterialGrade;
import com.medals.libsdatagenerator.model.matweb.SeriesInput;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions;
import com.medals.libsdatagenerator.model.nist.NistUrlOptions.ClassLabelType;
import com.medals.libsdatagenerator.sampler.PlasmaTempSampler;
import com.medals.libsdatagenerator.sampler.ResidualsInjector;
import com.medals.libsdatagenerator.util.CSVUtils;
import com.medals.libsdatagenerator.util.CommonUtils;
import com.medals.libsdatagenerator.util.InputCompositionProcessor;
import com.medals.libsdatagenerator.util.NISTUtils;
import com.medals.libsdatagenerator.util.SeleniumUtils;
import com.medals.libsdatagenerator.util.SpectrumUtils;
import org.apache.commons.csv.CSVPrinter;
import org.openqa.selenium.By;
import org.openqa.selenium.TimeoutException;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.io.IOException;
import java.io.PrintStream;
import java.net.HttpURLConnection;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * Service class for all NIST LIBS website related functionality.
 * 
 * @author Siddharth Prince | 17/12/24 13:21
 */

public class LIBSDataService {
    private static Logger logger = Logger.getLogger(LIBSDataService.class.getName());
    private final String DEFAULT_MATERIAL_FAMILY_PROFILE = "defaultProfile";

    public static LIBSDataService instance = null;
    private boolean firstComposition = true;
    private boolean newVariation = true;

    public static LIBSDataService getInstance() {
        if (instance == null) {
            instance = new LIBSDataService();
        }
        return instance;
    }

    public Map<String, String> processLIBSQueryParams(List<Element> elements, UserInputConfig config) {
        // Processing the information for each element and adding to the query params
        // hashmap
        // Sample query params:
        // composition=C:0.26;Mn:0.65;Si:0.22;Fe:98.87&mytext[]=C&myperc[]=0.26&spectra=C0-2,Mn0-2,Si0-2,Fe0-2&mytext[]=Mn&myperc[]=0.65&mytext[]=Si&myperc[]=0.22&mytext[]=Fe&myperc[]=98.87&low_w=200&limits_type=0&upp_w=600&show_av=2&unit=1&resolution=1000&temp=1&eden=1e17&maxcharge=2&min_rel_int=0.01&int_scale=1&libs=1
        // https://physics.nist.gov/cgi-bin/ASD/lines1.pl?composition=C%3A0.26%3BMn%3A0.65%3BSi%3A0.22%3BFe%3A98.87&mytext%5B%5D=C&myperc%5B%5D=0.26&spectra=C0-2%2CMn0-2%2CSi0-2%2CFe0-2&mytext%5B%5D=Mn&myperc%5B%5D=0.65&mytext%5B%5D=Si&myperc%5B%5D=0.22&mytext%5B%5D=Fe&myperc%5B%5D=98.87&low_w=200&limits_type=0&upp_w=600&show_av=2&unit=1&resolution=1000&temp=1&eden=1e17&maxcharge=2&min_rel_int=0.01&int_scale=1&libs=1
        Map<String, String> queryParams = new HashMap<>();

        // Creating composition string
        String composition = "";
        String spectra = "";
        for (Element element : elements) {
            composition = String.join(";", composition, element.toString());
            spectra = String.join(",", spectra, element.getSymbol() + "0-2");
        }

        // Adding remaining elements from full composition list
//        for (String element : LIBSDataGenConstants.STD_ELEMENT_LIST) {
//            if (!composition.contains(element)) {
//                composition = String.join(";", composition, element + ":0");
//                spectra = String.join(",", spectra, element + "0-2");
//            }
//        }

        // Add composition
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_COMPOSITION, composition.substring(1));

        // Add spectra
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_SPECTRA, spectra.substring(1));

        // Add min wavelength
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_LOW_W, config.minWavelength);

        // Add max wavelength
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_UPP_W, config.maxWavelength);

        // Add wavelength resolution
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_RESOLUTION, config.resolution);

        // Add plasma temperature
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_TEMP, config.plasmaTemp);

        // Add electron density
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_EDEN, config.electronDensity);

        // Add wavelength unit - default Nm (1)
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_UNIT, config.wavelengthUnit.getUrlParam());

        // Show wavelengths in:
        // Vacuum (< 200 nm) Air (200 - 2000 nm) Vacuum (> 2000 nm) - 2 (default)
        // Vacuum (all wavelengths) - 3
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_SHOW_AV, config.wavelengthCondition.getUrlParam());

        // Advanced input params
        // Add max ion charge
        // 2+, 3+, 4+, no limit (value set to 109 in URL)
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_MAXCHARGE, config.maxIonCharge.getUrlParam());

        // Add min relative intensity
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_MIN_REL_INT, config.minRelativeIntensity.getUrlParam());

        // Add intensity scale
        // Energy flux - 1 (default)
        // Photon flux - 2
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_INT_SCALE, config.intensityScale.getUrlParam());

        // The rest of the query params are kept constant. No direct input field mapped for these in NIST LIBS form.
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_LIMITS_TYPE, "0");
        queryParams.put(LIBSDataGenConstants.NIST_LIBS_QUERY_PARAM_LIBS, "1");

        return queryParams;
    }
    
    /**
     * Composes NIST LIBS URL (query) for fetching spectrum data for given input
     *
     * @param composition List of Elements in composition
     * @param config      User input configuration object containing all user input data
     * @param quitDriver  Whether to quit the Selenium driver after fetching (false to keep session alive)
     * @param remainderElementIdx Index of element with largest % composition
     * @return csv content if successful; HTTP_NOT_FOUND (404) error status string if failure.
     */
    public String fetchLIBSData(List<Element> composition, UserInputConfig config, boolean quitDriver, int remainderElementIdx) {
        SeleniumUtils seleniumUtils = SeleniumUtils.getInstance();

        try {
            if (!seleniumUtils.isDriverOnline()) {
                logger.warning("Driver not online - falling back to server request");
                Map<String, String> queryParams = processLIBSQueryParams(composition, config);
                seleniumUtils.connectToWebsite(
                        CommonUtils.getInstance().getUrl(LIBSDataGenConstants.NIST_LIBS_QUERY_URL_BASE, queryParams)
                );
            }
            NISTUtils nistUtils = new NISTUtils(seleniumUtils);

            // First composition: make initial server request and keep browser session alive
            if (firstComposition) {
                // Perform client-side recalculation with user's desired resolution
                nistUtils.setCorrectResolution(config.resolution);
                firstComposition = false;
                logger.info("First composition fetched - browser session kept alive for variations");
            } else { // Subsequent compositions: use client-side recalculation with existing browser session
                // Update element percentages in the form
                nistUtils.updateElementPercentages(composition);
                logger.info("Variation fetched using client-side recalculation");
            }

            // Find and click the Recalculate button
            WebElement recalcButton = seleniumUtils.waitForElementClickable(
                    By.name(LIBSDataGenConstants.NIST_LIBS_RECALC_BUTTON_NAME)
            );

            recalcButton.click();
            logger.info("Clicked Recalculate button for variation");

            try {
                // Wait for recalculation to complete
                WebDriverWait wait = seleniumUtils.getWait(2);
                wait.until(ExpectedConditions.alertIsPresent());

                logger.info("Alert detected");
                nistUtils.handleRecalculateAlert(composition, remainderElementIdx);

            } catch (TimeoutException e) {
                // No alert appeared within 2 seconds. Assume success.
                logger.info("No alert detected, proceeding to download.");
            }

            seleniumUtils.waitForElementPresent(By.name(LIBSDataGenConstants.NIST_LIBS_GET_CSV_BUTTON_HTML_TEXT));
            logger.info("Recalculation completed");

            return nistUtils.downloadCsvData();
        } catch (Exception e) {
            logger.log(Level.SEVERE, "Unable to fetch data from NIST LIBS website", e);
        } finally {
            if (quitDriver) {
                seleniumUtils.quitSelenium();
            }
        }
        return String.valueOf(HttpURLConnection.HTTP_NOT_FOUND);
    }
    
    /**
     * Fetches spectrum for specific plasma parameters during calibration.
     * Reuses existing Selenium session for performance.
     *
     * @param composition Material composition
     * @param config      User configuration
     * @param te          Plasma Temperature (eV)
     * @param ne          Electron Density (cm^-3)
     * @return CSV content string
     */
    public String fetchPlasmaZoneSpectrum(List<Element> composition, UserInputConfig config,
                                          double te, double ne, int remainderElementIdx) {
        SeleniumUtils seleniumUtils = SeleniumUtils.getInstance();
        
        try {
            // Ensure session is active (initial fetch should have been done)
            if (!seleniumUtils.isDriverOnline() || newVariation) {
                logger.info("Performing initial NIST server query for material: Te=" + te + " eV, Ne=" + ne + " cm^-3");
                // Do a full initial fetch to set up the page state
                config.plasmaTemp = String.valueOf(te);
                config.electronDensity = String.valueOf(ne);
                firstComposition = true;
                newVariation = false;
//                boolean quitDriver = config.isCompositionMode && !config.performVariations && !config.twoZone &&
//                        config.instrumentName.equals(LIBSDataGenConstants.SYNTH_GEN_FLOW);
                return fetchLIBSData(composition, config, false, remainderElementIdx);
            }
            
            NISTUtils nistUtils = new NISTUtils(seleniumUtils);
            
            // Use client-side update for Te/Ne via recalculate form
            nistUtils.updatePlasmaParameters(te, ne);
            
            // Download results from browser memory
            return nistUtils.downloadCsvData();
            
        } catch (Exception e) {
            logger.log(Level.SEVERE, "Failed to fetch calibration spectrum", e);
            newVariation = true; // Recover with fresh session on next attempt if error occurs
            return String.valueOf(HttpURLConnection.HTTP_NOT_FOUND);
        }
    }

    /**
     * Fetches and caches the 48-state (Te, Ne) discrete anchor grid for a given material composition.
     * Caches files locally in cache/nist/<materialGrade>_Te<Te>_Ne<Ne>.csv.
     */
    public Map<String, String> fetchAndCacheNistAnchorGrid(
            String materialGrade,
            List<Element> composition,
            double[] teGrid,
            double[] neGrid,
            double resolution) throws Exception {

        Map<String, String> nistGridCsvPaths = new LinkedHashMap<>();
        Path cacheDir = Path.of("cache", "nist");
        Files.createDirectories(cacheDir);

        UserInputConfig config = new UserInputConfig();
        config.resolution = String.valueOf((long) resolution);
        config.isCompositionMode = true;

        int remainderIdx = 0;
        for (int i = 0; i < composition.size(); i++) {
            if (composition.get(i).getPercentageComposition() > composition.get(remainderIdx).getPercentageComposition()) {
                remainderIdx = i;
            }
        }

        SeleniumUtils seleniumUtils = SeleniumUtils.getInstance();
        try {
            // Reset state flags: only the very first uncached query queries NIST server directly
            newVariation = true;
            firstComposition = true;

            for (double te : teGrid) {
                for (double ne : neGrid) {
                    String key = String.format(Locale.US, "%.1f_%.1E", te, ne);
                    String fileName = String.format(Locale.US, "%s_Te%.1f_Ne%.1E.csv", materialGrade, te, ne);
                    Path cacheFile = cacheDir.resolve(fileName);

                    if (Files.exists(cacheFile) && Files.size(cacheFile) > 0) {
                        logger.info("Using cached NIST grid file: " + cacheFile);
                        nistGridCsvPaths.put(key, cacheFile.toString());
                    } else {
                        logger.info("Fetching NIST spectrum for " + materialGrade + " (Te=" + te + ", Ne=" + ne + ") -> " + cacheFile);
                        String csvData = fetchPlasmaZoneSpectrum(composition, config, te, ne, remainderIdx);
                        if (csvData != null && !csvData.equals(String.valueOf(HttpURLConnection.HTTP_NOT_FOUND))) {
                            Files.writeString(cacheFile, csvData);
                            nistGridCsvPaths.put(key, cacheFile.toString());
                        } else {
                            logger.warning("Failed to fetch NIST spectrum for Te=" + te + ", Ne=" + ne);
                        }
                    }
                }
            }
        } finally {
            if (seleniumUtils.isDriverOnline()) {
                seleniumUtils.quitSelenium();
                newVariation = true;
                firstComposition = true;
                logger.info("Closed Selenium session after completing NIST grid for " + materialGrade);
            }
        }

        return nistGridCsvPaths;
    }

    /**
     * Derives a deterministic per-sample {@link Random} for Finotello noise injection
     * using SplitMix64 mixing of {@code (baseSeed, sampleIndex)}.
     * Falls back to an unseeded {@link Random} when {@code baseSeed} is {@code null}.
     */
    static Random deriveSampleNoiseRandom(Long baseSeed, int sampleIndex) {
        if (baseSeed == null) {
            return new Random();
        }
        long z = baseSeed + 0x9E3779B97F4A7C15L * (sampleIndex + 1L);
        z = (z ^ (z >>> 30)) * 0xBF58476D1CE4E5B9L;
        z = (z ^ (z >>> 27)) * 0x94D049BB133111EBL;
        z = z ^ (z >>> 31);
        return new Random(z);
    }

    /**
     * Executes the end-to-end Java forward synthesis chain for a single synthetic sample:
     * {@code NISTUtils.parseNistCsv -> SpectrumUtils.resampleToDetector -> SpectrumUtils.combineNZones -> SpectrumUtils.applyInstrumentResponseAndNoise}.
     * Always resamples via flux-conserving {@link SpectrumUtils#resampleToDetector}, passing a
     * zero-filled broadening array when {@code lineSpreadAddSigmaNm} is null or empty.
     */
    double[] synthesizeSpectrumFromZoneCsvs(
            List<String> zoneCsvs,
            List<PlasmaZone> plasmaZones,
            InstrumentProfile instrumentProfile,
            double scaleFactor,
            String wavelengthUnit,
            Random noiseRng) throws IOException {
        if (zoneCsvs == null || plasmaZones == null || zoneCsvs.isEmpty() || zoneCsvs.size() != plasmaZones.size()) {
            throw new IllegalArgumentException("Mismatch between zone CSVs and plasma zone definitions.");
        }

        List<double[]> fetchedZoneSpectra = new ArrayList<>(zoneCsvs.size());
        double[] detWl = instrumentProfile != null ? instrumentProfile.getWavelengthGrid() : null;

        for (String csvData : zoneCsvs) {
            Map<Double, Double> waveMap = NISTUtils.parseNistCsv(csvData, wavelengthUnit);
            Spectrum parsedSpectrum = new Spectrum(waveMap);
            double[] srcWl = parsedSpectrum.getWavelengths();
            double[] srcI = parsedSpectrum.getIntensities();
            if (srcWl.length < 2) {
                throw new IOException("Parsed NIST CSV contains fewer than 2 wavelength points.");
            }

            // One-time initialization of detector wavelength grid if instrument profile did not specify one
            if (detWl == null || detWl.length == 0) {
                detWl = srcWl;
                if (instrumentProfile != null) {
                    instrumentProfile.setWavelengthGrid(detWl);
                }
            }

            double[] addSigma;
            if (instrumentProfile != null
                    && instrumentProfile.getLineSpreadAddSigmaNm() != null
                    && !instrumentProfile.getLineSpreadAddSigmaNm().isEmpty()) {
                addSigma = instrumentProfile.getLineSpreadAddSigmaNm().stream()
                        .mapToDouble(Double::doubleValue)
                        .toArray();
            } else {
                // Pure flux-conserving boxcar integration (0.0 nm additional broadening) matching Python 1:1
                addSigma = new double[detWl.length];
            }

            double[] zoneSpectrum = SpectrumUtils.resampleToDetector(srcWl, srcI, detWl, addSigma);
            fetchedZoneSpectra.add(zoneSpectrum);
        }

        double[] combinedSpectrum = SpectrumUtils.combineNZones(fetchedZoneSpectra, plasmaZones);
        double finotelloBeta = instrumentProfile != null ? instrumentProfile.getFinotelloNoiseBeta() : 0.0;
        String emissionScale = (instrumentProfile != null && instrumentProfile.getEmissionScale() != null)
                ? instrumentProfile.getEmissionScale()
                : "absolute";
        return SpectrumUtils.applyInstrumentResponseAndNoise(
                combinedSpectrum,
                instrumentProfile != null ? instrumentProfile.getSpectralResponse() : null,
                scaleFactor,
                finotelloBeta,
                noiseRng,
                emissionScale
        );
    }

    private int fetchAndProcessSpectra(Map<String, Object> fetchedSpectralData, List<List<Element>> compositions,
                                       List<List<PlasmaZone>> plasmaZonesVariations, UserInputConfig config,
                                       MaterialGrade sourceMaterial, InstrumentProfile instrumentProfile,
                                       double scaleFactor, int startingSampleIndex) {
        int compositionsProcessed = 0;
        int sampleIndex = startingSampleIndex;
        PrintStream out = System.out;

        // Get selenium instance for reuse across variations
        SeleniumUtils seleniumUtils = SeleniumUtils.getInstance();
        try {

            // For each composition, fetch the CSV, parse it, store data
            for (List<Element> composition : compositions) {
                for (List<PlasmaZone> plasmaZones : plasmaZonesVariations) {
                    int currentSampleIndex = sampleIndex++;
                    // Store for each composition's *string ID* -> (wave -> intensity) & (element symbol -> percentage)
                    String csvData;
                    Map<String, Object> compWaveIntensityMap = new HashMap<>();
                    String compositionId = CommonUtils.getInstance().buildCompositionStringForFilename(composition);
                    logger.info("Applying instrument profile to synthetic spectra for " + compositionId +
                            " (" + sourceMaterial.getMaterialName() + ")");
                    List<String> fetchedZoneCsvs = new ArrayList<>(plasmaZones.size());
                    boolean zoneFetchFailed = false;
                    for (PlasmaZone plasmaZone : plasmaZones) {
                        double te = plasmaZone.getTe();
                        double ne = plasmaZone.getNe();
                        compositionId += String.format("_%.3f_%.3e", te, ne);

                        // Fetch CSV data from NIST
                        csvData = fetchPlasmaZoneSpectrum(composition, config, te, ne, sourceMaterial.getRemainderElementIdx());
                        // If fetch failed, skip this sample
                        if (csvData.equals(String.valueOf(HttpURLConnection.HTTP_NOT_FOUND))) {
                            logger.severe("Failed to fetch data for composition " + compositionId + " and plasma zone "
                                    + plasmaZone.toJson());
                            zoneFetchFailed = true;
                            break; // Stop if fails for even 1 plasma zone as combination won't work
                        }
                        logger.info("Fetched NIST spectrum for zone: " + plasmaZone.toJson());
                        fetchedZoneCsvs.add(csvData);
                    }
                    if (zoneFetchFailed) {
                        continue;
                    }
                    Random noiseRng = deriveSampleNoiseRandom(config != null ? config.seed : null, currentSampleIndex);
                    double[] finalCounts = synthesizeSpectrumFromZoneCsvs(
                            fetchedZoneCsvs,
                            plasmaZones,
                            instrumentProfile,
                            scaleFactor,
                            config.wavelengthUnit.getUnitString(),
                            noiseRng
                    );
                    List<Double> scaledSpectrum = new ArrayList<>();
                    for (double val : finalCounts) {
                        scaledSpectrum.add(val);
                    }

                    compWaveIntensityMap.put(LIBSDataGenConstants.SPECTRAL_DATA_MAP_KEY_SPECTRA, scaledSpectrum);

                    // Also store element symbols + their percentages
                    Map<String, Double> elemMap = new HashMap<>();
                    for (Element elem : composition) {
                        elemMap.put(elem.getSymbol(), elem.getPercentageComposition());
                    }
                    compWaveIntensityMap.put(LIBSDataGenConstants.SPECTRAL_DATA_MAP_KEY_COMPOSITIONS, elemMap);

                    // Add class label columns based on configuration
                    // If user explicitly specified a class type, only add that specific column
                    // Otherwise, add both material grade name and material type columns by default
                    if (config.classLabelTypeExplicitlySet) {
                        // User explicitly selected a class type
                        if (config.classLabelType != ClassLabelType.COMPOSITION_PERCENTAGE) {
                            // Add only the specific class column requested
                            String classLabelColumnName = getClassLabelColumnName(config.classLabelType);
                            String classLabel = generateClassLabel(config.classLabelType, sourceMaterial);
                            compWaveIntensityMap.put(classLabelColumnName, classLabel);
                        }
                        // For composition percentages (type 1), no additional class column is needed as the individual element columns serve as the class labels
                    } else {
                        // Default behavior: add both material columns
                        String gradeLabel = generateClassLabel(ClassLabelType.MATERIAL_GRADE_NAME, sourceMaterial);
                        String typeLabel = generateClassLabel(ClassLabelType.MATERIAL_TYPE, sourceMaterial);
                        compWaveIntensityMap.put(LIBSDataGenConstants.CSV_HEADER_MATERIAL_GRADE_NAME, gradeLabel);
                        compWaveIntensityMap.put(LIBSDataGenConstants.CSV_HEADER_MATERIAL_TYPE, typeLabel);
                    }
                    fetchedSpectralData.put(compositionId, compWaveIntensityMap);
                }
                newVariation = true;

                // Calculate progress
                CommonUtils.printProgressBar(compositionsProcessed + 1, compositions.size(), "samples completed", out);
                compositionsProcessed++;
            }

            // Print newline after progress bar completion
            CommonUtils.finishProgressBar(compositions.size(), out);
        } catch (Exception e) {
            throw new RuntimeException("Error while processing compositions for NIST website", e);
        } finally {
            // Clean up: close the browser session if it's still open
            if (seleniumUtils.isDriverOnline()) {
                seleniumUtils.quitSelenium();
                logger.info("Browser session closed after processing all compositions");
            }
        }
        return sampleIndex;
    }

    public void generateDataset(List<MaterialGrade> materialGrades, UserInputConfig config,
                                InstrumentProfile instrumentProfile) throws Exception {

        // Initialise instrument profile with single default plasma zone if no config file present
        if (instrumentProfile ==  null) {
            instrumentProfile = new InstrumentProfile(null, null, null);
            logger.info("Instrument not found. Creating new profile with default parameters.");
        }
        instrumentProfile.addMaterialFamilyProfile(generateDefaultMaterialFamilyProfile(config));

        Set<Double> allWavelengths = new TreeSet<>();
        Map<String, Object> fetchedSpectralData = new HashMap<>();
        int globalSampleIndex = 0;

        for (MaterialGrade materialGrade : materialGrades) {
            List<List<Element>> compositions = new ArrayList<>(); // Dummy list of list just to hold one composition for compatability
            compositions.add(materialGrade.getComposition());

            List<List<PlasmaZone>> plasmaZones = new ArrayList<>();
            MaterialFamilyProfile familyProfile = getMaterialFamilyProfileForMaterialGrade(materialGrade, config.twoZone,
                    instrumentProfile);
            plasmaZones.add(familyProfile.getPlasmaZones());
            config.resolution = String.valueOf(familyProfile.getResolution());

            if (config.performVariations) {
                if (config.variationMode == NistUrlOptions.VariationMode.DIRICHLET) {
                    if (materialGrade.getParentSeries().getOverviewGuid() == null) {
                        System.out.println("Please provide an overview GUID to generate variations.");
                        logger.severe("Overview GUID not present for Dirichlet sampling for "
                                + CommonUtils.getInstance().buildCompositionString(materialGrade.getComposition()) + ". Skipping!");
                        continue;
                    }
                    compositions = CompositionalVariations.getInstance().generateCompositionalVariations(materialGrade, config);

                    if (compositions != null && !compositions.isEmpty()) {
                        logger.warning("Compositional variations successfully generated for input: " + materialGrade);
                    } else {
                        logger.warning("No compositions generated for input: " + materialGrade);
                    }
                }

                if (config.variationMode == NistUrlOptions.VariationMode.PLASMATEMP) {
                    plasmaZones.addAll(PlasmaTempSampler.getInstance().sample(familyProfile.getPlasmaZones(),
                            config.numSamples, config.relativeStdDeviation, config.seed));
                }

                // Apply coating to all variations of material if this is a coated series
                if (materialGrade.getParentSeries().isCoated()) {
                    SeriesInput series = materialGrade.getParentSeries();
                    compositions = InputCompositionProcessor.getInstance().applyCoating(compositions,
                            series.getCoatingElement(), config.scaleCoating);
                }
            }

            if (!config.performVariations && config.injectResiduals && config.numSamples > 1) {
                compositions.clear();
                for (int s = 0; s < config.numSamples; s++) {
                    compositions.add(materialGrade.getComposition());
                }
            }

            if (config.injectResiduals) {
                compositions = ResidualsInjector.getInstance().injectResidualsBatch(
                        compositions, config.residualsProbability, config.seed);
            }

            System.out.println("Fetching LIBS spectra from NIST for " + materialGrade.getMaterialName());
            double resolvedScaleFactor = resolveGradeScaleFactor(materialGrade, familyProfile);
            globalSampleIndex = fetchAndProcessSpectra(fetchedSpectralData, compositions, plasmaZones, config, materialGrade,
                    instrumentProfile, resolvedScaleFactor, globalSampleIndex);
            logger.info("Successfully fetched LIBS data for composition: " + materialGrade);
        }
        fetchedSpectralData.put(LIBSDataGenConstants.SPECTRAL_DATA_MAP_KEY_WAVELENGTHS, instrumentProfile.getWavelengthGrid());
        writeSpectralDataToMasterCsv(fetchedSpectralData, config);

    }

    private void writeSpectralDataToMasterCsv(Map<String, Object> fetchedSpectralData, UserInputConfig config) {

        try {
            // Create data/ path in tool home
            Path dataDirPath = Paths.get(config.csvDirPath);
            if (!Files.exists(dataDirPath)) {
                Files.createDirectories(dataDirPath);
            }

            // Write a single "master CSV" with all results
            // Get sorted wavelengths stored in fetchedSpectra from InstrumentProfile
            double[] sortedWavelengths = (double[]) fetchedSpectralData.remove(LIBSDataGenConstants.SPECTRAL_DATA_MAP_KEY_WAVELENGTHS);
            // Use STD_ELEMENT_LIST for header and row structure for elements
            List<String> sortedSymbols = new ArrayList<>(Arrays.asList(LIBSDataGenConstants.STD_ELEMENT_LIST));
            Collections.sort(sortedSymbols); // Ensure canonical order

            // Build header
            List<String> header = buildHeader(config, sortedWavelengths, sortedSymbols);

            // Write out to "master.csv" inside savePath
            Path masterCsvPath = Paths.get(config.csvDirPath, LIBSDataGenConstants.MASTER_DATASET_FILENAME);
            // Ensure the 'header' List<String> is converted to String[] for getCsvPrinter

            String[] headerArray = header.toArray(new String[0]);
            try (CSVPrinter printer = CSVUtils.getCsvPrinter(masterCsvPath, config.appendMode, headerArray)) {
                // If appending, and the file might have already existed and had data (and thus headers),
                // CSVUtils.getCsvPrinter when appendMode=true opens without writing new headers.
                // If not appending, or if appending and file is new, headers are written by CSVUtils.

                // Each composition => one row
                for (String compId : fetchedSpectralData.keySet()) {
                    // Get the specific element maps for the row
                    Map<String, Object> compSpectralData = (Map<String, Object>) fetchedSpectralData.get(compId);
                    List<Double> spectrum = (ArrayList<Double>) compSpectralData.get(LIBSDataGenConstants.SPECTRAL_DATA_MAP_KEY_SPECTRA);
                    Map<String, Double> elemMap = (Map<String, Double>) compSpectralData.get(LIBSDataGenConstants.SPECTRAL_DATA_MAP_KEY_COMPOSITIONS);
                    String gradeLabel = (String) compSpectralData.get(LIBSDataGenConstants.CSV_HEADER_MATERIAL_GRADE_NAME);
                    String typeLabel = (String) compSpectralData.get(LIBSDataGenConstants.CSV_HEADER_MATERIAL_TYPE);

                    List<String> row = new ArrayList<>();
                    row.add(compId);

                    // Add intensity values of spectrum to row
                    for (Double intensity : spectrum) {
                        row.add(String.valueOf(intensity));
                    }

                    // For each element symbol FROM STD_ELEMENT_LIST, add the percentage
                    for (String sym : sortedSymbols) {
                        // Correctly gets 0 if element not in this specific compId's map
                        Double pct = elemMap.getOrDefault(sym, 0.0);
                        row.add(String.valueOf(pct));
                    }

                    if (gradeLabel != null) {
                        row.add(gradeLabel);
                    }
                    if (typeLabel != null) {
                        row.add(typeLabel);
                    }

                    printer.printRecord(row);
                }

                logger.info("Master dataset saved to: " + masterCsvPath.toAbsolutePath()); // Enhanced log

            } catch (IOException e) {
                logger.log(Level.SEVERE, "Error writing master dataset CSV", e);
            }
        } catch (Exception e) {
            logger.log(Level.SEVERE, "Error writing master dataset CSV", e);
        }
    }

    private List<String> buildHeader(UserInputConfig config, double[] sortedWavelengths, List<String> sortedSymbols) {
        List<String> header = new ArrayList<>();
        header.add("composition");
        // Add wave columns
        for (double w : sortedWavelengths) {
            header.add(String.valueOf(w));
        }
        // Add element columns
        header.addAll(sortedSymbols);

        // Add class label columns based on configuration
        // If user explicitly specified a class type, only add that specific column
        // Otherwise, add both material grade name and material type columns by default
        if (config.classLabelTypeExplicitlySet) {
            // User explicitly selected a class type
            if (config.classLabelType != ClassLabelType.COMPOSITION_PERCENTAGE) {
                // Add only the specific class column requested
                String classLabelColumnName = getClassLabelColumnName(config.classLabelType);
                header.add(classLabelColumnName);
            }
            // For composition percentages (type 1), no additional class column is needed as the individual element columns serve as the class labels
        } else {
            // Default behavior: add both material columns
            header.add(LIBSDataGenConstants.CSV_HEADER_MATERIAL_GRADE_NAME);
            header.add(LIBSDataGenConstants.CSV_HEADER_MATERIAL_TYPE);
        }
        return header;
    }

    /**
     * Gets the column name for the class label based on the class label type
     */
    private String getClassLabelColumnName(ClassLabelType classLabelType) {
        return switch (classLabelType) {
            case MATERIAL_GRADE_NAME -> LIBSDataGenConstants.CSV_HEADER_MATERIAL_GRADE_NAME;
            case MATERIAL_TYPE -> LIBSDataGenConstants.CSV_HEADER_MATERIAL_TYPE;
            default -> throw new IllegalStateException("Unexpected value: " + classLabelType);
        };
    }

    /**
     * Generates the class label value for a given composition
     */
    private String generateClassLabel(ClassLabelType classLabelType, MaterialGrade sourceMaterial) {
        return switch (classLabelType) {
            case MATERIAL_GRADE_NAME -> {
                if (sourceMaterial != null && sourceMaterial.getMaterialName() != null && !sourceMaterial.getMaterialName().isEmpty()) {
                    yield sourceMaterial.getMaterialName();
                } else {
                    yield "Unknown Grade"; // Fallback for missing material names
                }
            }
            case MATERIAL_TYPE -> {
                if (sourceMaterial != null && sourceMaterial.getParentSeries() != null) {
                    yield processSeriesKeyToMaterialType(sourceMaterial.getParentSeries().getSeriesKey());
                } else {
                    yield "Unknown Type"; // Fallback for missing series information
                }
            }
            default -> throw new IllegalStateException("Unexpected value: " + classLabelType);
        };
    }

    /**
     * Converts series key to readable material type by replacing dots and underscores with spaces
     */
    public String processSeriesKeyToMaterialType(String seriesKey) {
        if (seriesKey == null || seriesKey.equals(LIBSDataGenConstants.DIRECT_ENTRY)) {
            return "Direct Entry";
        }
        
        // Convert dots and underscores to spaces
        return seriesKey.replace('.', ' ').replace('_', ' ');
    }

    private MaterialFamilyProfile generateDefaultMaterialFamilyProfile(UserInputConfig config) {
        MaterialFamilyProfile materialFamilyProfile = new MaterialFamilyProfile(DEFAULT_MATERIAL_FAMILY_PROFILE);
        PlasmaZone defaultPlasmaZone = new PlasmaZone(Double.parseDouble(config.plasmaTemp),
                Double.parseDouble(config.electronDensity), 1.0, 0.0);
        materialFamilyProfile.setPlasmaZones(new  ArrayList<>(List.of(defaultPlasmaZone)));
        materialFamilyProfile.setScaleFactor(36501.135); // average of 5 available family profiles
        materialFamilyProfile.setResolution(3000);
        return materialFamilyProfile;
    }

    /**
     * Resolves the per-grade calibration scale factor from {@code familyProfile.materialScaleFactors},
     * falling back null-safely to {@code familyProfile.getScaleFactor()} for uncalibrated/synthetic grades.
     */
    static double resolveGradeScaleFactor(MaterialGrade materialGrade, MaterialFamilyProfile familyProfile) {
        if (familyProfile == null) {
            return 1.0;
        }
        double familyScale = familyProfile.getScaleFactor();
        Map<String, Double> materialScaleFactors = familyProfile.getMaterialScaleFactors();
        String gradeName = materialGrade != null ? materialGrade.getMaterialName() : null;
        if (gradeName != null && materialScaleFactors != null) {
            Double gradeScale = materialScaleFactors.getOrDefault(gradeName, familyScale);
            if (gradeScale != null && Double.isFinite(gradeScale)) {
                return gradeScale;
            }
        }
        return familyScale;
    }

    private MaterialFamilyProfile getMaterialFamilyProfileForMaterialGrade(MaterialGrade materialGrade, Boolean twoZone,
                                                                           InstrumentProfile instrumentProfile) {
        MaterialFamilyProfile familyProfile = instrumentProfile.getMaterialFamilyProfile(
                materialGrade.getParentSeries().getSeriesKey());
        // use default plasma profile if specific material family profile not available
        if (familyProfile == null) {
            familyProfile = instrumentProfile.getMaterialFamilyProfile(DEFAULT_MATERIAL_FAMILY_PROFILE);
        } else if (!twoZone) {
            MaterialFamilyProfile tempMaterialFamilyProfile = instrumentProfile.
                    getMaterialFamilyProfile(DEFAULT_MATERIAL_FAMILY_PROFILE);
            tempMaterialFamilyProfile.setScaleFactor(familyProfile.getScaleFactor());
            tempMaterialFamilyProfile.setMaterialScaleFactors(familyProfile.getMaterialScaleFactors());
            familyProfile = tempMaterialFamilyProfile;
        }
        return familyProfile;
    }
}
